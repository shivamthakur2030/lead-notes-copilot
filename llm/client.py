
import os
import time
import logging

from dotenv import load_dotenv
from google import genai
from google.genai import types

from database import SessionLocal
from models import LLMCallDB

from llm.schemas import AnalysisOutput, FollowupOutput
from llm.prompts import (
    build_analysis_prompt,
    PROMPT_VERSION,
    build_followup_prompt,
    FOLLOWUP_PROMPT_VERSION
)

from pydantic import ValidationError
import httpx

from llm.exceptions import (
    LLMGenerationError,
    LLMOutputError,
    LLMTimeoutError,
    LLMConfigurationError
) 

load_dotenv()

logger = logging.getLogger(__name__)

API_KEY = os.getenv("GEMINI_API_KEY")
MODEL_NAME = os.getenv("GEMINI_MODEL")

if not API_KEY:
    raise ValueError("GEMINI_API_KEY is missing")

if not MODEL_NAME:
    raise ValueError("GEMINI_MODEL is missing")


client = genai.Client(
    api_key=API_KEY,
    http_options=types.HttpOptions(
        timeout=30_000,
        retry_options=types.HttpRetryOptions(
            attempts=3,
            initial_delay=1.0,
            max_delay=3.0,
            exp_base=2.0,
            jitter=1.0,
            http_status_codes=[
                408,
                429,
                500,
                502,
                503,
                504,
                529
            ]
        )
    )
)

def save_llm_call(
    endpoint,
    lead_id,
    prompt_version,
    input_tokens,
    output_tokens,
    thoughts_tokens,
    total_tokens,
    latency_ms,
    success,
    error_type=None,
    attempt_count=1,
    raw_output=None,
    session_factory=None
):
    session_factory = session_factory or SessionLocal
    db = session_factory()

    try:
        record = LLMCallDB(
            endpoint=endpoint,
            lead_id=lead_id,
            model_name=MODEL_NAME,
            prompt_version=prompt_version,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            thoughts_tokens=thoughts_tokens,
            total_tokens=total_tokens,
            latency_ms=latency_ms,
            attempt_count=attempt_count,
            success=success,
            error_type=error_type,
            raw_output=raw_output
        )

        db.add(record)
        db.commit()

    except Exception:
        db.rollback()
        logger.exception("Failed to save LLM call record")

    finally:
        db.close()



def classify_provider_error(exc: Exception) -> Exception:
    """
    Convert Gemini provider exceptions into application exceptions.
    """

    # Preserve exceptions already classified by our application.
    if isinstance(
        exc,
        (
            LLMGenerationError,
            LLMOutputError,
            LLMTimeoutError,
            LLMConfigurationError
        )
    ):
        return exc

    status_code = getattr(exc, "code", None)

    if status_code in (401, 403):
        classified = LLMConfigurationError(
            "Gemini authentication or configuration failed"
        )

    elif status_code == 408 or isinstance(
        exc, (TimeoutError, httpx.TimeoutException)
    ):
        classified = LLMTimeoutError(
            "Gemini request timed out"
        )

    elif status_code == 429 or (
        isinstance(status_code, int) and status_code >= 500
    ):
        classified = LLMGenerationError(
            "Gemini provider is temporarily unavailable"
        )

    else:
        classified = LLMGenerationError(
            "Gemini API request failed"
        )

    # Preserve repair metadata when available.
    for attribute in ("attempt_count", "raw_output", "responses"):
        if hasattr(exc, attribute):
            setattr(
                classified,
                attribute,
                getattr(exc, attribute)
            )

    return classified

def generate_text(
    prompt: str,
    endpoint: str = "manual_test",
    lead_id: int | None = None,
    prompt_version: str = "v1"
) -> dict:

    start_time = time.perf_counter()

    try:
        response = client.models.generate_content(
            model=MODEL_NAME,
            contents=prompt
        )

        latency_ms = round(
            (time.perf_counter() - start_time) * 1000,
            2
        )

        if not response.text:
            raise RuntimeError("Gemini returned an empty response")

        usage = response.usage_metadata

        input_tokens = getattr(
            usage, "prompt_token_count", 0
        ) or 0

        output_tokens = getattr(
            usage, "candidates_token_count", 0
        ) or 0

        thoughts_tokens = getattr(
            usage, "thoughts_token_count", 0
        ) or 0

        total_tokens = getattr(
            usage, "total_token_count", 0
        ) or 0

        save_llm_call(
            endpoint=endpoint,
            lead_id=lead_id,
            prompt_version=prompt_version,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            thoughts_tokens=thoughts_tokens,
            total_tokens=total_tokens,
            latency_ms=latency_ms,
            success=True
        )

        return {
            "text": response.text,
            "model_name": MODEL_NAME,
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "thoughts_tokens": thoughts_tokens,
            "total_tokens": total_tokens,
            "latency_ms": latency_ms
        }

    except Exception as exc:

        latency_ms = round(
            (time.perf_counter() - start_time) * 1000,
            2
        )

        save_llm_call(
            endpoint=endpoint,
            lead_id=lead_id,
            prompt_version=prompt_version,
            input_tokens=0,
            output_tokens=0,
            thoughts_tokens=0,
            total_tokens=0,
            latency_ms=latency_ms,
            success=False,
            error_type=type(exc).__name__
        )

        raise


def generate_structured_output(
    prompt: str,
    output_schema,
    temperature: float = 0.1,
    session_factory=None 
):
    """
    Generate structured output with one repair attempt
    if the first response fails Pydantic validation.
    """

    config = types.GenerateContentConfig(
        response_mime_type="application/json",
        response_json_schema=output_schema.model_json_schema(),
        temperature=temperature
    )

    # First attempt
    response = client.models.generate_content(
        model=MODEL_NAME,
        contents=prompt,
        config=config
    )

    if not response.text:
        raise LLMOutputError(
            "Gemini returned an empty response"
        )

    raw_outputs = [response.text]
    responses = [response]

    try:
        validated_output = output_schema.model_validate_json(
            response.text
        )

        return {
            "output": validated_output,
            "responses": responses,
            "raw_outputs": raw_outputs,
            "attempt_count": 1
        }

    except ValidationError as first_error:

        logger.warning(
            "Invalid structured output. Attempting one repair."
        )

        # Build repair prompt
        repair_prompt = f"""
Your previous response did not satisfy the required JSON schema.

ORIGINAL TASK:
{prompt}

INVALID OUTPUT:
<invalid_output>
{response.text}
</invalid_output>

VALIDATION ERRORS:
{first_error}

Please correct the output.

Rules:
- Return valid JSON only.
- Follow the required schema exactly.
- Do not invent information.
- Preserve the original meaning wherever possible.
"""

        # Second attempt: repair
        try:
            repair_response = client.models.generate_content(
                model=MODEL_NAME,
                contents=repair_prompt,
                config=config
            )

            responses.append(repair_response)

            if not repair_response.text:
                error = LLMOutputError(
                    "Gemini returned empty output during repair"
                )
                error.attempt_count = 2
                error.raw_output = (
                    "\n--- REPAIR ATTEMPT ---\n".join(
                        raw_outputs
                    )
                )
                error.responses = responses
                raise error

            raw_outputs.append(repair_response.text)

        except LLMOutputError:
            raise

        except Exception as exc:
            exc.attempt_count = 2
            exc.raw_output = (
                "\n--- REPAIR ATTEMPT ---\n".join(
                    raw_outputs
                )
            )
            exc.responses = responses
            raise

        # Second Pydantic validation
        try:
            validated_output = output_schema.model_validate_json(
                repair_response.text
            )

            return {
                "output": validated_output,
                "responses": responses,
                "raw_outputs": raw_outputs,
                "attempt_count": 2
            }

        except ValidationError as second_error:
            error = LLMOutputError(
                "Gemini output remained invalid after repair"
            )
            error.attempt_count = 2
            error.raw_output = (
                "\n--- REPAIR ATTEMPT ---\n".join(raw_outputs)
            )
            error.responses = responses
            raise error from second_error



def analyze_lead_notes(
    notes: str,
    lead_id: int,
    lead_status: str,
    note_count: int,
    first_note_at: str,
    last_note_at: str,
    session_factory=None
) -> dict:

    prompt = build_analysis_prompt(
        notes=notes,
        lead_status=lead_status,
        note_count=note_count,
        first_note_at=first_note_at,
        last_note_at=last_note_at
    )

    start_time = time.perf_counter()

    try:
        result = generate_structured_output(
            prompt=prompt,
            output_schema=AnalysisOutput,
            temperature=0.1,
            session_factory=session_factory
        )

        analysis = result["output"]
        responses = result["responses"]
        raw_outputs = result["raw_outputs"]
        attempt_count = result["attempt_count"]

        input_tokens = 0
        output_tokens = 0
        thoughts_tokens = 0
        total_tokens = 0

        for response in responses:
            usage = response.usage_metadata

            input_tokens += getattr(usage, "prompt_token_count", 0) or 0
            output_tokens += getattr(usage, "candidates_token_count", 0) or 0
            thoughts_tokens += getattr(usage, "thoughts_token_count", 0) or 0
            total_tokens += getattr(usage, "total_token_count", 0) or 0

        latency_ms = round(
            (time.perf_counter() - start_time) * 1000, 2
        )

        save_llm_call(
            endpoint="lead_analysis",
            lead_id=lead_id,
            prompt_version=PROMPT_VERSION,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            thoughts_tokens=thoughts_tokens,
            total_tokens=total_tokens,
            latency_ms=latency_ms,
            success=True,
            attempt_count=attempt_count,
            raw_output="\n--- REPAIR ATTEMPT ---\n".join(raw_outputs),
            session_factory=session_factory
        )

        return {
            "analysis": analysis.model_dump(),
            "model_name": MODEL_NAME,
            "prompt_version": PROMPT_VERSION,
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "thoughts_tokens": thoughts_tokens,
            "total_tokens": total_tokens,
            "latency_ms": latency_ms
        }

    except Exception as exc:
        latency_ms = round(
            (time.perf_counter() - start_time) * 1000, 2
        )

        classified = classify_provider_error(exc)

        responses = getattr(classified, "responses", [])
        raw_output = getattr(classified, "raw_output", None)
        attempt_count = getattr(
            classified, "attempt_count", len(responses) or 1
        )

        input_tokens = 0
        output_tokens = 0
        thoughts_tokens = 0
        total_tokens = 0

        for response in responses:
            usage = response.usage_metadata

            if usage:
                input_tokens += getattr(usage, "prompt_token_count", 0) or 0
                output_tokens += getattr(usage, "candidates_token_count", 0) or 0
                thoughts_tokens += getattr(usage, "thoughts_token_count", 0) or 0
                total_tokens += getattr(usage, "total_token_count", 0) or 0

        save_llm_call(
            endpoint="lead_analysis",
            lead_id=lead_id,
            prompt_version=PROMPT_VERSION,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            thoughts_tokens=thoughts_tokens,
            total_tokens=total_tokens,
            latency_ms=latency_ms,
            success=False,
            error_type=type(classified).__name__,
            attempt_count=attempt_count,
            raw_output=raw_output,
            session_factory=session_factory
        )

        if classified is exc:
            raise

        raise classified from exc


def generate_followup_draft(
    lead_name: str,
    company_name: str,
    lead_status: str,
    analysis: dict,
    notes: list[str],
    lead_id: int,
    session_factory=None
) -> dict:

    prompt = build_followup_prompt(
        lead_name=lead_name,
        company_name=company_name,
        lead_status=lead_status,
        analysis=analysis,
        notes=notes
    )

    start_time = time.perf_counter()

    try:
        # Generate structured output with one repair attempt
        result = generate_structured_output(
            prompt=prompt,
            output_schema=FollowupOutput,
            temperature=0.3,
            session_factory=session_factory 
        )

        followup = result["output"]
        responses = result["responses"]
        raw_outputs = result["raw_outputs"]
        attempt_count = result["attempt_count"]

        # Aggregate token usage across attempts
        input_tokens = 0
        output_tokens = 0
        thoughts_tokens = 0
        total_tokens = 0

        for response in responses:
            usage = response.usage_metadata

            input_tokens += getattr(
                usage, "prompt_token_count", 0
            ) or 0

            output_tokens += getattr(
                usage, "candidates_token_count", 0
            ) or 0

            thoughts_tokens += getattr(
                usage, "thoughts_token_count", 0
            ) or 0

            total_tokens += getattr(
                usage, "total_token_count", 0
            ) or 0

        latency_ms = round(
            (time.perf_counter() - start_time) * 1000,
            2
        )

        save_llm_call(
            endpoint="followup_draft",
            lead_id=lead_id,
            prompt_version=FOLLOWUP_PROMPT_VERSION,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            thoughts_tokens=thoughts_tokens,
            total_tokens=total_tokens,
            latency_ms=latency_ms,
            success=True,
            attempt_count=attempt_count,
            raw_output="\n--- REPAIR ATTEMPT ---\n".join(raw_outputs),
            session_factory=session_factory
        )

        return {
            "followup": followup.model_dump(),
            "model_name": MODEL_NAME,
            "prompt_version": FOLLOWUP_PROMPT_VERSION,
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "thoughts_tokens": thoughts_tokens,
            "total_tokens": total_tokens,
            "latency_ms": latency_ms
        }

    except Exception as exc:
        latency_ms = round(
            (time.perf_counter() - start_time) * 1000,
            2
        )

        classified = classify_provider_error(exc)

        responses = getattr(classified, "responses", [])
        raw_output = getattr(classified, "raw_output", None)
        attempt_count = getattr(
            classified,
            "attempt_count",
            len(responses) or 1
        )

        input_tokens = 0
        output_tokens = 0
        thoughts_tokens = 0
        total_tokens = 0

        for response in responses:
            usage = response.usage_metadata

            if usage:
                input_tokens += getattr(
                    usage, "prompt_token_count", 0
                ) or 0
                output_tokens += getattr(
                    usage, "candidates_token_count", 0
                ) or 0
                thoughts_tokens += getattr(
                    usage, "thoughts_token_count", 0
                ) or 0
                total_tokens += getattr(
                    usage, "total_token_count", 0
                ) or 0

        save_llm_call(
            endpoint="followup_draft",
            lead_id=lead_id,
            prompt_version=FOLLOWUP_PROMPT_VERSION,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            thoughts_tokens=thoughts_tokens,
            total_tokens=total_tokens,
            latency_ms=latency_ms,
            success=False,
            error_type=type(classified).__name__,
            attempt_count=attempt_count,
            raw_output=raw_output,
            session_factory=session_factory 
        )

        if classified is exc:
            raise

        raise classified from exc 