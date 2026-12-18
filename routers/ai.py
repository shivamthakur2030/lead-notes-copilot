
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from database import get_db
from services.analysis_service import (
    analyze_and_save_lead,
    generate_and_save_followup,
    AnalysisNotFoundError
)

from llm.exceptions import (
    LLMGenerationError,
    LLMOutputError,
    LLMTimeoutError,
    LLMConfigurationError
)

from llm.quota import LLMQuotaExceeded
from auth import verify_api_key

router = APIRouter()

@router.post("/leads/{lead_id}/analyze")
def analyze_lead(
    lead_id: int,
    db: Session = Depends(get_db),
    _: bool = Depends(verify_api_key)
):
    try:
        return analyze_and_save_lead(db, lead_id)

    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc))

    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    except LLMQuotaExceeded as exc:
        raise HTTPException(status_code=429, detail=str(exc))

    except LLMTimeoutError:
        raise HTTPException(
            status_code=504,
            detail="AI service request timed out"
        )

    except LLMConfigurationError:
        raise HTTPException(
            status_code=500,
            detail="AI service configuration error"
        )
    
    except LLMGenerationError:
        raise HTTPException(
            status_code=503,
            detail="AI service temporarily unavailable"
        )

    except LLMOutputError:
        raise HTTPException(
            status_code=502,
            detail="AI returned invalid output"
        )


@router.post("/leads/{lead_id}/followup-draft")
def create_followup_draft(
    lead_id: int,
    db: Session = Depends(get_db),
    _: bool = Depends(verify_api_key)
):
    try:
        return generate_and_save_followup(db, lead_id)

    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc))

    except AnalysisNotFoundError as exc:
        raise HTTPException(status_code=409, detail=str(exc))

    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    except LLMQuotaExceeded as exc:
        raise HTTPException(status_code=429, detail=str(exc))

    except LLMTimeoutError:
        raise HTTPException(
            status_code=504,
            detail="Follow-up generation request timed out"
        )

    except LLMConfigurationError:
        raise HTTPException(
            status_code=500,
            detail="AI service configuration error"
        )

    except LLMGenerationError:
        raise HTTPException(
            status_code=503,
            detail="Follow-up generation service temporarily unavailable"
        )

    except LLMOutputError:
        raise HTTPException(
            status_code=502,
            detail="AI returned invalid follow-up output"
        )
