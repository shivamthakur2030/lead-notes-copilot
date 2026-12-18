
from llm.prompts import (
    build_lead_analysis_prompt,
    PROMPT_VERSION
)

sample_note = """
Customer Rahul from ABC Technologies is interested
in our premium package but thinks the pricing is high.
He requested a follow-up next Monday.
"""

prompt = build_lead_analysis_prompt(sample_note)

print("Prompt Version:", PROMPT_VERSION)
print("\nGenerated Prompt:\n")
print(prompt)
