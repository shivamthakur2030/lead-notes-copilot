from datetime import datetime
from typing import Optional

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field
)

class LeadCreate(BaseModel):
    name: str
    email: EmailStr
    company: str


class LeadResponse(LeadCreate):
    id: int
    status: str

    model_config = ConfigDict(from_attributes=True)


class LeadUpdate(BaseModel):
    name: Optional[str] = None
    email: Optional[EmailStr] = None
    company: Optional[str] = None
    status: Optional[str] = None

    model_config = ConfigDict(extra="forbid")


class NoteCreate(BaseModel):
    content: str = Field(min_length=1)


class NoteResponse(NoteCreate):
    id: int
    lead_id: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
