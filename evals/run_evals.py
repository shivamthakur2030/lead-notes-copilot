
import argparse
import json
import logging
import time
from pathlib import Path

import models

from evals.database import EvalSessionLocal
from services.analysis_service import analyze_and_save_lead
from llm.prompts import PROMPT_VERSION


BASE_DIR = Path(__file__).resolve().parent
CASES_FILE = BASE_DIR / "cases.json"
RESULTS_FILE = BASE_DIR / f"results_{PROMPT_VERSION}.json"

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def load_cases():
    with open(CASES_FILE, "r", encoding="utf-8") as file:
        return json.load(file)


def load_existing_results():
    if not RESULTS_FILE.exists():
        return {}

    with open(RESULTS_FILE, "r", encoding="utf-8") as file:
        previous_results = json.load(file)

    if not isinstance(previous_results, list):
        raise ValueError("Existing results JSON must contain a list.")

    results_by_key = {}

    for result in previous_results:
        key = (result["case_id"], result["prompt_version"])
        results_by_key[key] = result

    return results_by_key


def save_results(results_by_key, cases):
    case_order = {
        case["id"]: index
        for index, case in enumerate(cases)
    }

    results = sorted(
        results_by_key.values(),
        key=lambda result: case_order.get(result["case_id"], 999)
    )

    with open(RESULTS_FILE, "w", encoding="utf-8") as file:
        json.dump(results, file, indent=4, ensure_ascii=False)


def build_result(case, lead_id, analysis):
    return {
        "case_id": case["id"],
        "lead_id": lead_id,
        "prompt_version": PROMPT_VERSION,
        "expected_intent": case["expected_intent"],
        "predicted_intent": analysis.intent_level,
        "expected_objection_keywords": case["expected_objection_keywords"],
        "predicted_objections": analysis.objections or [],
        "enough_information": analysis.enough_information,
        "summary": analysis.summary,
        "next_action": analysis.next_action,
        "status": "success"
    }


def run_evaluations(limit=1, start_index=0):

    cases = load_cases()
    results_by_key = load_existing_results()

    db = EvalSessionLocal()
    processed_count = 0

    try:
        selected_cases = cases[start_index:start_index + limit]

        if not selected_cases:
            print("No evaluation cases found for the selected range.")
            return

        for index, case in enumerate(selected_cases, start=start_index):

            case_number = index + 1
            email = f"eval{case_number}@example.com"
            result_key = (case["id"], PROMPT_VERSION)

            print(f"\nRunning {case['id']}...")

            lead = (
                db.query(models.LeadDB)
                .filter(models.LeadDB.email == email)
                .first()
            )

            if not lead:
                print(f"Evaluation lead not found: {email}")
                continue

            # If a successful result is already in JSON, do not repeat it.
            previous_result = results_by_key.get(result_key)

            if previous_result and previous_result.get("status") == "success":
                print(f"Already present in results file: {case['id']}")
                continue

            # Check PostgreSQL before making another Gemini call.
            existing = (
                db.query(models.AIAnalysisDB)
                .filter(
                    models.AIAnalysisDB.lead_id == lead.id,
                    models.AIAnalysisDB.prompt_version == PROMPT_VERSION
                )
                .order_by(models.AIAnalysisDB.created_at.desc())
                .first()
            )

            if existing:
                print(f"Recovering saved analysis from database: {case['id']}")

                result = build_result(
                    case=case,
                    lead_id=lead.id,
                    analysis=existing
                )

                results_by_key[result_key] = result
                save_results(results_by_key, cases)
                processed_count += 1
                continue

            try:
                output = analyze_and_save_lead(
                    db=db,
                    lead_id=lead.id,
                    session_factory=EvalSessionLocal
                )

                result = {
                    "case_id": case["id"],
                    "lead_id": lead.id,
                    "prompt_version": PROMPT_VERSION,
                    "expected_intent": case["expected_intent"],
                    "predicted_intent": output["intent_level"],
                    "expected_objection_keywords":
                        case["expected_objection_keywords"],
                    "predicted_objections": output["objections"],
                    "enough_information": output["enough_information"],
                    "summary": output["summary"],
                    "next_action": output["next_action"],
                    "status": "success"
                }

                print(f"Predicted intent: {output['intent_level']}")
                print("Evaluation successful!")

            except Exception as exc:
                db.rollback()

                logger.exception(
                    "Evaluation failed for %s", case["id"]
                )

                result = {
                    "case_id": case["id"],
                    "lead_id": lead.id,
                    "prompt_version": PROMPT_VERSION,
                    "expected_intent": case["expected_intent"],
                    "status": "failed",
                    "error": type(exc).__name__
                }

            results_by_key[result_key] = result
            save_results(results_by_key, cases)
            processed_count += 1

            # Respect the application's global RPM limit.
            if index < start_index + len(selected_cases) - 1:
                time.sleep(16)

        print("\nEvaluation run completed.")
        print(f"Results saved to: {RESULTS_FILE}")
        print(f"Cases processed or recovered: {processed_count}")
        print(f"Total results in file: {len(results_by_key)}")

    finally:
        db.close()


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--limit",
        type=int,
        default=1,
        help="Number of evaluation cases to run"
    )

    parser.add_argument(
        "--start",
        type=int,
        default=0,
        help="Zero-based starting index"
    )

    args = parser.parse_args()

    if args.limit < 1 or args.start < 0:
        parser.error("--limit must be positive and --start non-negative")

    run_evaluations(
        limit=args.limit,
        start_index=args.start
    )
