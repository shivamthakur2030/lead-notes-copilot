from llm.schemas import LeadAnalysis

sample_data = {
    "customer_name": "Rahul",
    "company_name": "ABC Technologies",
    "interest_level": "High",
    "objections": ["Pricing"],
    "recommended_action": "Follow up next Monday"
}

analysis = LeadAnalysis.model_validate(sample_data)

print("Validation successful!")
print(analysis.model_dump())
print("\nJSON Schema:")
print(LeadAnalysis.model_json_schema())
