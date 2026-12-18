
from llm.schemas import FollowupOutput

sample_data = {
    "subject": "Following up on our CRM discussion",
    "body": """Hi Rahul,

It was great speaking with you about your
lead management challenges at Infosys.

I'd be happy to arrange a product demo
covering data migration and integration.

Please let me know a convenient time.

Best regards,
Sales Team"""
}

email = FollowupOutput.model_validate(sample_data)

print("Validation successful!")
print(email.model_dump())
