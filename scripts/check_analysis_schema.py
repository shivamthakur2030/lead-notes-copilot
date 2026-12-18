
from llm.schemas import AnalysisOutput

sample_data = {
    "summary": "Rahul from Infosys is interested in the product but has concerns about integration.",
    "intent_level": "high",
    "objections": [
        "Data migration",
        "Integration with existing tools"
    ],
    "next_action": "Schedule a product demo addressing integration concerns.",
    "enough_information": True
}

analysis = AnalysisOutput.model_validate(sample_data)

print("Validation successful!")
print(analysis.model_dump())
