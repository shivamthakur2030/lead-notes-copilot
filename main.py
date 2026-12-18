from fastapi import FastAPI, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import func, Integer

import models 
from database import engine, get_db
from schemas import LeadCreate, LeadResponse, LeadUpdate, NoteCreate, NoteResponse
from services.analysis_service import analyze_and_save_lead
from llm.exceptions import LLMGenerationError, LLMOutputError
from llm.quota import LLMQuotaExceeded
from routers.ai import router as ai_router
from auth import verify_api_key


app = FastAPI(title="Lead Notes Copilot")

app.include_router(ai_router)

@app.get("/")
def home():
    return {"message": "Lead Notes Copilot API"}


@app.post("/leads", response_model=LeadResponse)
def create_lead(
    lead: LeadCreate,
    db: Session = Depends(get_db)
):
    db_lead = models.LeadDB(**lead.model_dump())

    db.add(db_lead)
    db.commit()
    db.refresh(db_lead)

    return db_lead


@app.get("/leads", response_model=list[LeadResponse])
def get_leads(
    search: str | None = None,
    company: str | None = None,
    limit: int = Query(default=10, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db)
):
    query = db.query(models.LeadDB)

    if search:
        query = query.filter(
            models.LeadDB.name.ilike(f"%{search}%")
        )

    if company:
        query = query.filter(
            models.LeadDB.company.ilike(f"%{company}%")
        )

    return query.offset(offset).limit(limit).all()


@app.get("/leads/{lead_id}", response_model=LeadResponse)
def get_lead(lead_id: int, db: Session = Depends(get_db)):
    lead = db.query(models.LeadDB).filter(
        models.LeadDB.id == lead_id
    ).first()

    if lead is None:
        raise HTTPException(
            status_code=404,
            detail="Lead not found"
        )

    return lead


@app.patch("/leads/{lead_id}", response_model=LeadResponse)
def update_lead(
    lead_id: int,
    updates: LeadUpdate,
    db: Session = Depends(get_db)
):
    lead = db.query(models.LeadDB).filter(
        models.LeadDB.id == lead_id
    ).first()

    if lead is None:
        raise HTTPException(status_code=404, detail="Lead not found")

    update_data = updates.model_dump(exclude_unset=True)

    for field, value in update_data.items():
        setattr(lead, field, value)

    db.commit()
    db.refresh(lead)

    return lead


@app.delete("/leads/{lead_id}")
def delete_lead(lead_id: int, db: Session = Depends(get_db)):
    lead = db.query(models.LeadDB).filter(
        models.LeadDB.id == lead_id
    ).first()

    if lead is None:
        raise HTTPException(status_code=404, detail="Lead not found")

    db.delete(lead)
    db.commit()

    return {"message": "Lead deleted successfully"}

@app.post("/leads/{lead_id}/notes", response_model=NoteResponse)
def create_note(
    lead_id: int,
    note: NoteCreate,
    db: Session = Depends(get_db)
):
    lead = db.query(models.LeadDB).filter(
        models.LeadDB.id == lead_id
    ).first()

    if lead is None:
        raise HTTPException(status_code=404, detail="Lead not found")

    db_note = models.NoteDB(
        lead_id=lead_id,
        content=note.content
    )

    db.add(db_note)
    db.commit()
    db.refresh(db_note)

    return db_note

@app.get("/leads/{lead_id}/notes", response_model=list[NoteResponse])
def get_notes(lead_id: int, db: Session = Depends(get_db)):
    lead = db.query(models.LeadDB).filter(
        models.LeadDB.id == lead_id
    ).first()

    if lead is None:
        raise HTTPException(status_code=404, detail="Lead not found")

    return (
        db.query(models.NoteDB)
        .filter(models.NoteDB.lead_id == lead_id)
        .order_by(models.NoteDB.id.desc())
        .all()
    )

@app.get("/analytics/overview")
def analytics_overview(db: Session = Depends(get_db)):
    total_leads = db.query(models.LeadDB).count()
    total_notes = db.query(models.NoteDB).count()

    leads_without_notes = (
        db.query(models.LeadDB)
        .filter(~models.LeadDB.notes.any())
        .count()
    )

    return {
        "total_leads": total_leads,
        "total_notes": total_notes,
        "leads_without_notes": leads_without_notes
    }

@app.get("/analytics/notes-per-lead")
def notes_per_lead(db: Session = Depends(get_db)):
    results = (
        db.query(
            models.LeadDB.id.label("lead_id"),
            models.LeadDB.name,
            func.count(models.NoteDB.id).label("total_notes")
        )
        .outerjoin(
            models.NoteDB,
            models.LeadDB.id == models.NoteDB.lead_id
        )
        .group_by(models.LeadDB.id, models.LeadDB.name)
        .all()
    )

    return [
        {
            "lead_id": row.lead_id,
            "name": row.name,
            "total_notes": row.total_notes
        }
        for row in results
    ]


@app.get("/analytics/ai-usage")
def ai_usage_analytics(
    db: Session = Depends(get_db),
    _: bool = Depends(verify_api_key)
):
    # Overall usage statistics
    stats = db.query(
        func.count(models.LLMCallDB.id).label("total_calls"),
        func.sum(
            func.cast(models.LLMCallDB.success, Integer)
        ).label("successful_calls"),
        func.sum(
            func.cast(~models.LLMCallDB.success, Integer)
        ).label("failed_calls"),
        func.coalesce(
            func.sum(models.LLMCallDB.input_tokens), 0
        ).label("input_tokens"),
        func.coalesce(
            func.sum(models.LLMCallDB.output_tokens), 0
        ).label("output_tokens"),
        func.coalesce(
            func.sum(models.LLMCallDB.thoughts_tokens), 0
        ).label("thoughts_tokens"),
        func.coalesce(
            func.sum(models.LLMCallDB.total_tokens), 0
        ).label("total_tokens"),
        func.coalesce(
            func.avg(models.LLMCallDB.latency_ms), 0
        ).label("average_latency_ms")
    ).one()

    # Usage grouped by endpoint, prompt version and model
    grouped_usage = db.query(
        models.LLMCallDB.endpoint,
        models.LLMCallDB.prompt_version,
        models.LLMCallDB.model_name,
        func.count(models.LLMCallDB.id).label("total_calls"),
        func.sum(
            func.cast(models.LLMCallDB.success, Integer)
        ).label("successful_calls"),
        func.sum(
            func.cast(~models.LLMCallDB.success, Integer)
        ).label("failed_calls"),
        func.coalesce(
            func.sum(models.LLMCallDB.total_tokens), 0
        ).label("total_tokens"),
        func.coalesce(
            func.avg(models.LLMCallDB.latency_ms), 0
        ).label("average_latency_ms")
    ).group_by(
        models.LLMCallDB.endpoint,
        models.LLMCallDB.prompt_version,
        models.LLMCallDB.model_name
    ).all() 

    return {
        "overall": {
            "total_calls": stats.total_calls or 0,
            "successful_calls": stats.successful_calls or 0,
            "failed_calls": stats.failed_calls or 0,
            "input_tokens": stats.input_tokens,
            "output_tokens": stats.output_tokens,
            "thoughts_tokens": stats.thoughts_tokens,
            "total_tokens": stats.total_tokens,
            "average_latency_ms": round(
                float(stats.average_latency_ms), 2
            )
        },
        "usage_by_endpoint": [
            {
                "endpoint": row.endpoint,
                "prompt_version": row.prompt_version,
                "model_name": row.model_name,
                "total_calls": row.total_calls,
                "successful_calls": row.successful_calls or 0,
                "failed_calls": row.failed_calls or 0,
                "total_tokens": row.total_tokens,
                "average_latency_ms": round(
                    float(row.average_latency_ms), 2
                )
            }
            for row in grouped_usage
        ]
    }


@app.get("/leads/{lead_id}/analyses")
def get_lead_analyses(
    lead_id: int,
    db: Session = Depends(get_db),
    _: bool = Depends(verify_api_key)
):
    # Verify lead exists
    lead = db.query(models.LeadDB).filter(
        models.LeadDB.id == lead_id
    ).first()

    if not lead:
        raise HTTPException(
            status_code=404,
            detail="Lead not found"
        )

    # Fetch analysis history
    analyses = (
        db.query(models.AIAnalysisDB)
        .filter(
            models.AIAnalysisDB.lead_id == lead_id
        )
        .order_by(
            models.AIAnalysisDB.created_at.desc()
        )
        .all()
    )

    return {
        "lead_id": lead_id,
        "total_analyses": len(analyses),
        "analyses": [
            {
                "id": item.id,
                "summary": item.summary,
                "intent_level": item.intent_level,
                "objections": item.objections,
                "next_action": item.next_action,
                "enough_information": item.enough_information,
                "notes_used": item.notes_used,
                "notes_truncated": item.notes_truncated,
                "note_count": item.note_count,
                "model_name": item.model_name,
                "prompt_version": item.prompt_version,
                "created_at": item.created_at
            }
            for item in analyses
        ]
    }

