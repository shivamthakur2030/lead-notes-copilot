import pytest
from unittest.mock import patch, MagicMock

from llm.client import generate_structured_output
from llm.schemas import AnalysisOutput
from llm.exceptions import LLMOutputError
from llm.client import analyze_lead_notes


VALID_JSON = """
{
    "summary": "The lead is interested in the product.",
    "intent_level": "high",
    "objections": ["Pricing"],
    "next_action": "Schedule a product demo.",
    "enough_information": true
}
"""

def test_structured_output_valid_on_first_attempt():
    mock_response = MagicMock()
    mock_response.text = VALID_JSON

    with patch(
        "llm.client.client.models.generate_content",
        return_value=mock_response
    ) as mock_gemini:

        result = generate_structured_output(
            "Analyze this lead.",
            AnalysisOutput
        )

    assert isinstance(result["output"], AnalysisOutput)
    assert result["attempt_count"] == 1
    assert len(result["responses"]) == 1
    mock_gemini.assert_called_once()


def test_structured_output_repairs_invalid_output():
    invalid_response = MagicMock()
    invalid_response.text = '{"summary": "Missing required fields"}'

    valid_response = MagicMock()
    valid_response.text = VALID_JSON

    with patch(
        "llm.client.client.models.generate_content",
        side_effect=[invalid_response, valid_response]
    ) as mock_gemini:

        result = generate_structured_output(
            "Analyze this lead.",
            AnalysisOutput
        )

    assert isinstance(result["output"], AnalysisOutput)
    assert result["attempt_count"] == 2
    assert len(result["responses"]) == 2
    assert mock_gemini.call_count == 2


def test_structured_output_fails_after_repair():
    invalid_response_1 = MagicMock()
    invalid_response_1.text = '{"summary": "Invalid output"}'

    invalid_response_2 = MagicMock()
    invalid_response_2.text = '{"summary": "Still invalid"}'

    with patch(
        "llm.client.client.models.generate_content",
        side_effect=[invalid_response_1, invalid_response_2]
    ) as mock_gemini:

        with pytest.raises(LLMOutputError):
            generate_structured_output(
                "Analyze this lead.",
                AnalysisOutput
            )

    assert mock_gemini.call_count == 2

def test_analysis_failure_logs_repair_attempt_details():
    error = LLMOutputError("Invalid output after repair")

    response1 = MagicMock()
    response1.usage_metadata.prompt_token_count = 100
    response1.usage_metadata.candidates_token_count = 20
    response1.usage_metadata.thoughts_token_count = 10
    response1.usage_metadata.total_token_count = 130

    response2 = MagicMock()
    response2.usage_metadata.prompt_token_count = 120
    response2.usage_metadata.candidates_token_count = 30
    response2.usage_metadata.thoughts_token_count = 15
    response2.usage_metadata.total_token_count = 165

    error.responses = [response1, response2]
    error.attempt_count = 2
    error.raw_output = "Invalid JSON from both attempts"

    with patch(
        "llm.client.generate_structured_output",
        side_effect=error
    ), patch(
        "llm.client.save_llm_call"
    ) as mock_save:

        with pytest.raises(LLMOutputError):
            analyze_lead_notes(
                notes="Interested in the product.",
                lead_id=30,
                lead_status="active",
                note_count=1,
                first_note_at="2026-12-14",
                last_note_at="2026-12-14"
            )

    logged_data = mock_save.call_args.kwargs

    assert logged_data["success"] is False
    assert logged_data["attempt_count"] == 2
    assert logged_data["input_tokens"] == 220
    assert logged_data["output_tokens"] == 50
    assert logged_data["thoughts_tokens"] == 25
    assert logged_data["total_tokens"] == 295
    assert logged_data["raw_output"] == error.raw_output

import httpx

from llm.client import classify_provider_error
from llm.exceptions import (
    LLMGenerationError,
    LLMTimeoutError,
    LLMConfigurationError
)


def test_classify_authentication_error():
    error = Exception("Unauthorized")
    error.code = 401

    result = classify_provider_error(error)

    assert isinstance(result, LLMConfigurationError)


def test_classify_rate_limit_error():
    error = Exception("Rate limit exceeded")
    error.code = 429

    result = classify_provider_error(error)

    assert isinstance(result, LLMGenerationError)


def test_classify_server_error():
    error = Exception("Internal server error")
    error.code = 503

    result = classify_provider_error(error)

    assert isinstance(result, LLMGenerationError)


def test_classify_timeout_error():
    error = httpx.ReadTimeout("Request timed out")

    result = classify_provider_error(error)

    assert isinstance(result, LLMTimeoutError)


def test_classify_http_408_as_timeout():
    error = Exception("Request timeout")
    error.code = 408

    result = classify_provider_error(error)

    assert isinstance(result, LLMTimeoutError)
