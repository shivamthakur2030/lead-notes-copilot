
from pydantic import BaseModel, Field, ConfigDict
from typing import Literal


class LeadAnalysis(BaseModel):

    model_config = ConfigDict(extra="forbid")

    customer_name: str | None = Field(
        description="Customer's name, or null if unavailable."
    )

    company_name: str | None = Field(
        description="Customer's company, or null if unavailable."
    )

    interest_level: Literal[
        "High", "Medium", "Low", "Unknown"
    ] = Field(
        description="Customer's level of interest."
    )

    objections: list[str] = Field(
        description="List of objections explicitly mentioned."
    )

    recommended_action: str = Field(
        description="Recommended next sales action."
    )

class AnalysisOutput(BaseModel):

    summary: str = Field(
        min_length=1,
        max_length=600
    )

    intent_level: Literal[
        "low", "medium", "high"
    ]

    objections: list[str] = Field(
        max_length=5
    )

    next_action: str = Field(
        min_length=1,
        max_length=300
    )

    enough_information: bool


class FollowupOutput(BaseModel):

    subject: str = Field(
        min_length=1,
        max_length=120
    )

    body: str = Field(
        min_length=1,
        max_length=1500
    )

