
from database import SessionLocal
from llm.quota import check_llm_quota, LLMQuotaExceeded

db = SessionLocal()

try:
    check_llm_quota(db)
    print("Quota available. Request can proceed.")

except LLMQuotaExceeded as exc:
    print("Quota blocked:", exc)

finally:
    db.close()
