from datetime import datetime

from sqlalchemy import (Column, ForeignKey, String, Integer, Float, Text, DateTime, Boolean, JSON, func)
from sqlalchemy.orm import declarative_base, relationship, Mapped, mapped_column

Base = declarative_base()

class LeadDB(Base):
    __tablename__ = "leads"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    email = Column(String, nullable=False)
    company = Column(String, nullable=False)
    status = Column(String, nullable=False, server_default="New")

    notes: Mapped[list["NoteDB"]] = relationship(
    back_populates="lead",
    cascade="all, delete-orphan"
    )

class NoteDB(Base):
    __tablename__ = "notes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    lead_id: Mapped[int] = mapped_column(
        ForeignKey("leads.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    content: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
    DateTime(timezone=True),
    nullable=False,
    server_default=func.now()
    )

    lead: Mapped["LeadDB"] = relationship(back_populates="notes")


class LLMCallDB(Base):
    __tablename__ = "llm_calls"

    id = Column(Integer, primary_key=True, index=True)

    endpoint = Column(String(100), nullable=False)

    lead_id = Column(
        Integer,
        ForeignKey("leads.id", ondelete="SET NULL"),
        nullable=True,
        index=True
    )

    model_name = Column(String(100), nullable=False)
    prompt_version = Column(String(50), nullable=False)

    input_tokens = Column(Integer, default=0, nullable=False)
    output_tokens = Column(Integer, default=0, nullable=False)
    thoughts_tokens = Column(Integer, default=0, nullable=False)
    total_tokens = Column(Integer, default=0, nullable=False)

    latency_ms = Column(Float, nullable=False)
    attempt_count = Column(Integer, default=1, nullable=False)

    success = Column(Boolean, default=False, nullable=False)
    error_type = Column(String(100), nullable=True)
    raw_output = Column(Text, nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )


class AIAnalysisDB(Base):
    __tablename__ = "ai_analyses"

    id = Column(Integer, primary_key=True, index=True)

    lead_id = Column(
        Integer,
        ForeignKey("leads.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    summary = Column(Text, nullable=False)
    intent_level = Column(String(20), nullable=False)
    objections = Column(JSON, nullable=False)
    next_action = Column(String(300), nullable=False)

    enough_information = Column(Boolean, nullable=False)

    notes_used = Column(Integer, nullable=False)
    notes_truncated = Column(Boolean, nullable=False)
    note_count = Column(Integer, nullable=False)

    first_note_at = Column(
        DateTime(timezone=True),
        nullable=True
    )

    last_note_at = Column(
        DateTime(timezone=True),
        nullable=True
    )

    model_name = Column(String(100), nullable=False)
    prompt_version = Column(String(50), nullable=False)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )
