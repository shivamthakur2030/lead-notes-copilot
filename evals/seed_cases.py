
import json
from pathlib import Path

import models
from evals.database import EvalSessionLocal, eval_engine


BASE_DIR = Path(__file__).resolve().parent
CASES_FILE = BASE_DIR / "cases.json"


def seed_evaluation_cases():
    with open(CASES_FILE, "r", encoding="utf-8") as file:
        cases = json.load(file)

    models.Base.metadata.create_all(bind=eval_engine)

    db = EvalSessionLocal()

    try:
        for index, case in enumerate(cases, start=1):
            # Create one synthetic lead per evaluation case
            lead = models.LeadDB(
                name=f"Evaluation Lead {index}",
                email=f"eval{index}@example.com",
                company=f"Evaluation Company {index}",
                status="new"
            )

            db.add(lead)
            db.flush()

            # Create notes for this lead
            for note_content in case["notes"]:
                note = models.NoteDB(
                    lead_id=lead.id,
                    content=note_content
                )
                db.add(note)

            print(f"Seeded {case['id']} -> Lead ID: {lead.id}")

        db.commit()

        print("\nSuccessfully seeded all evaluation cases!")
        print(f"Total cases: {len(cases)}")

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    seed_evaluation_cases()
