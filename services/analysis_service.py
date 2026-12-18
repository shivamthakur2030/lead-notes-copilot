
from sqlalchemy.orm import Session

import models
from llm.client import analyze_lead_notes, generate_followup_draft
from llm.quota import check_llm_quota

MAX_NOTES = 10
MAX_NOTE_CHARS = 3000
MAX_TOTAL_CHARS = 12000

class AnalysisNotFoundError(Exception):
    pass

def analyze_and_save_lead(
    db: Session,
    lead_id: int,
    session_factory=None
) -> dict:

    # 1. Fetch lead
    lead = db.query(models.LeadDB).filter(
        models.LeadDB.id == lead_id
    ).first()

    if not lead:
        raise LookupError("Lead not found")

    # 2. Count all notes
    note_count = (
        db.query(models.NoteDB)
        .filter(models.NoteDB.lead_id == lead_id)
        .count()
    )

    if note_count == 0:
        raise ValueError("No notes found for this lead")

    # 3. Fetch the latest 10 notes
    recent_notes = (
        db.query(models.NoteDB)
        .filter(models.NoteDB.lead_id == lead_id)
        .order_by(
            models.NoteDB.created_at.desc(),
            models.NoteDB.id.desc()
        )
        .limit(MAX_NOTES)
        .all()
    )

    # 4. Prepare notes within character limits
    selected_notes = []
    remaining_chars = MAX_TOTAL_CHARS
    notes_truncated = note_count > len(recent_notes)

    for note in recent_notes:
        if remaining_chars <= 0:
            notes_truncated = True
            break

        content = note.content

        if len(content) > MAX_NOTE_CHARS:
            content = content[:MAX_NOTE_CHARS]
            notes_truncated = True

        if len(content) > remaining_chars:
            content = content[:remaining_chars]
            notes_truncated = True

        if not content.strip():
            notes_truncated = True
            continue  

        selected_notes.append((note, content))
        remaining_chars -= len(content)

        if remaining_chars == 0:
            break

    # Restore chronological order for Gemini
    selected_notes.reverse()

    notes_used = len(selected_notes)

    combined_notes = "\n\n".join(
        f"Note {index + 1}: {content}"
        for index, (_, content) in enumerate(selected_notes)
    )

    # Metadata across the complete note history
    first_note = (
        db.query(models.NoteDB)
        .filter(models.NoteDB.lead_id == lead_id)
        .order_by(models.NoteDB.created_at.asc(),
                  models.NoteDB.id.asc())
        .first()
    )

    last_note = recent_notes[0]

    first_note_at = first_note.created_at.isoformat()
    last_note_at = last_note.created_at.isoformat()

    if not selected_notes:
      raise ValueError("No usable note content found for analysis")

    check_llm_quota(db, lead_id)


    # 5. Call Gemini
    result = analyze_lead_notes(
        notes=combined_notes,
        lead_id=lead_id,
        lead_status=lead.status,
        note_count=note_count,
        first_note_at=first_note_at,
        last_note_at=last_note_at,
        session_factory=session_factory
    )
    analysis = result["analysis"]

    # 6. Save analysis in PostgreSQL
    db_analysis = models.AIAnalysisDB(
        lead_id=lead_id,
        summary=analysis["summary"],
        intent_level=analysis["intent_level"],
        objections=analysis["objections"],
        next_action=analysis["next_action"],
        enough_information=analysis["enough_information"],
        notes_used=notes_used,
        notes_truncated=notes_truncated,
        note_count=note_count,
        first_note_at=first_note.created_at,
        last_note_at=last_note.created_at,
        model_name=result["model_name"],
        prompt_version=result["prompt_version"]
    )

    try:
        db.add(db_analysis)
        db.commit()
        db.refresh(db_analysis)

    except Exception:
        db.rollback()
        raise

    # 7. Return saved analysis
    return {
        "id": db_analysis.id,
        "lead_id": db_analysis.lead_id,
        "summary": db_analysis.summary,
        "intent_level": db_analysis.intent_level,
        "objections": db_analysis.objections,
        "next_action": db_analysis.next_action,
        "enough_information": db_analysis.enough_information,
        "notes_used": db_analysis.notes_used,
        "notes_truncated": db_analysis.notes_truncated,
        "note_count": db_analysis.note_count,
        "model_name": db_analysis.model_name,
        "prompt_version": db_analysis.prompt_version,
        "created_at": db_analysis.created_at
    }


def generate_and_save_followup(
    db: Session,
    lead_id: int,
    session_factory=None
) -> dict:

    # 1. Fetch lead
    lead = db.query(models.LeadDB).filter(
        models.LeadDB.id == lead_id
    ).first()

    if not lead:
        raise LookupError("Lead not found")

    # 2. Fetch latest analysis
    latest_analysis = (
        db.query(models.AIAnalysisDB)
        .filter(models.AIAnalysisDB.lead_id == lead_id)
        .order_by(
            models.AIAnalysisDB.created_at.desc(),
            models.AIAnalysisDB.id.desc()
        )
        .first()
    )

    if not latest_analysis:
        raise AnalysisNotFoundError(
            "No analysis exists for this lead. Analyze the lead first."
        )

    # 3. Fetch latest notes
    recent_notes = (
        db.query(models.NoteDB)
        .filter(models.NoteDB.lead_id == lead_id)
        .order_by(
            models.NoteDB.created_at.desc(),
            models.NoteDB.id.desc()
        )
        .limit(MAX_NOTES)
        .all()
    )

    # 4. Apply note character limits
    selected_notes = []
    remaining_chars = MAX_TOTAL_CHARS

    for note in recent_notes:
        if remaining_chars <= 0:
            break

        content = note.content[:MAX_NOTE_CHARS]
        content = content[:remaining_chars]

        if content.strip():
            selected_notes.append(content)
            remaining_chars -= len(content)

    # Restore chronological order
    selected_notes.reverse()

    if not selected_notes:
        raise ValueError("No usable notes found for this lead")

    # 5. Prepare latest analysis
    analysis_data = {
        "summary": latest_analysis.summary,
        "intent_level": latest_analysis.intent_level,
        "objections": latest_analysis.objections,
        "next_action": latest_analysis.next_action,
        "enough_information": latest_analysis.enough_information
    }

    # 6. Check quota immediately before Gemini
    check_llm_quota(db, lead_id)

    # 7. Generate follow-up draft
    result = generate_followup_draft(
        lead_name=lead.name,
        company_name=lead.company,
        lead_status=lead.status,
        analysis=analysis_data,
        notes=selected_notes,
        lead_id=lead_id,
        session_factory=session_factory
    )

    # 8. Return draft
    return {
        "lead_id": lead_id,
        "subject": result["followup"]["subject"],
        "body": result["followup"]["body"],
        "model_name": result["model_name"],
        "prompt_version": result["prompt_version"],
        "input_tokens": result["input_tokens"],
        "output_tokens": result["output_tokens"],
        "total_tokens": result["total_tokens"],
        "latency_ms": result["latency_ms"]
    }
