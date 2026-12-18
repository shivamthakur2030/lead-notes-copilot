from llm.prompts import (
    FOLLOWUP_PROMPT_VERSION,
    build_followup_prompt,
)

sample_analysis = {
    "summary": "Rahul is interested in an AI CRM solution.",
    "intent_level": "high",
    "objections": ["Data migration"],
    "next_action": "Schedule a product demo.",
    "enough_information": True,
}

sample_notes = [
    "Rahul from Infosys is interested in our CRM.",
    "He requested a demo and has concerns about data migration.",
]

prompt = build_followup_prompt(
    lead_name="Rahul Sharma",
    company_name="Infosys",
    lead_status="qualified",
    analysis=sample_analysis,
    notes=sample_notes,
)

print("Prompt version:", FOLLOWUP_PROMPT_VERSION)
print(prompt)