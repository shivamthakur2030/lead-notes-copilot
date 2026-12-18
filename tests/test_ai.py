
from unittest.mock import patch
from llm.quota import LLMQuotaExceeded
from llm.exceptions import LLMGenerationError
from llm.exceptions import LLMOutputError

def test_analyze_lead_without_notes(client):

    # Create a lead without notes
    payload = {
        "name": "No Notes User",
        "email": "nonotes@example.com",
        "company": "Test Company"
    }

    response = client.post("/leads", json=payload)

    assert response.status_code == 200

    lead_id = response.json()["id"]

    # Gemini must not be called when no notes exist
    with patch(
        "services.analysis_service.analyze_lead_notes"
    ) as mock_gemini:

        response = client.post(
            f"/leads/{lead_id}/analyze"
        )
        print("Response:", response.status_code, response.json())

        assert response.status_code == 422

        mock_gemini.assert_not_called()


def test_followup_without_analysis(client):

    # Create a lead
    payload = {
        "name": "Followup Test User",
        "email": "followup@example.com",
        "company": "Test Company"
    }

    response = client.post("/leads", json=payload)

    assert response.status_code == 200

    lead_id = response.json()["id"]

    # Gemini must not be called without an analysis
    with patch(
        "services.analysis_service.generate_followup_draft"
    ) as mock_gemini:

        response = client.post(
            f"/leads/{lead_id}/followup-draft"
        )

        assert response.status_code == 409

        assert "No analysis exists" in response.json()["detail"]

        mock_gemini.assert_not_called()


def test_analyze_lead_successfully(client):

    # Create a lead
    lead_payload = {
        "name": "Rahul Sharma",
        "email": "rahul@example.com",
        "company": "Infosys"
    }

    lead_response = client.post("/leads", json=lead_payload)
    assert lead_response.status_code == 200

    lead_id = lead_response.json()["id"]

    # Add a sales note
    note_response = client.post(
        f"/leads/{lead_id}/notes",
        json={
            "content": "Rahul is interested in our CRM. "
                       "He requested a product demo."
        }
    )

    assert note_response.status_code == 200

    # Mock Gemini response
    mock_result = {
        "analysis": {
            "summary": "Rahul is interested in our CRM.",
            "intent_level": "high",
            "objections": ["Data migration"],
            "next_action": "Schedule a product demo.",
            "enough_information": True
        },
        "model_name": "gemini-test-model",
        "prompt_version": "analysis_v1",
        "input_tokens": 100,
        "output_tokens": 50,
        "thoughts_tokens": 0,
        "total_tokens": 150,
        "latency_ms": 500
    }

    with patch(
        "services.analysis_service.analyze_lead_notes",
        return_value=mock_result
    ) as mock_gemini:

        response = client.post(
            f"/leads/{lead_id}/analyze"
        )

        assert response.status_code == 200

        data = response.json()

        assert data["lead_id"] == lead_id
        assert data["summary"] == "Rahul is interested in our CRM."
        assert data["intent_level"] == "high"
        assert data["objections"] == ["Data migration"]
        assert data["next_action"] == "Schedule a product demo."
        assert data["enough_information"] is True

        mock_gemini.assert_called_once()


def test_followup_generation_successfully(client):

    # Create a lead
    lead_payload = {
        "name": "Rahul Sharma",
        "email": "rahul@example.com",
        "company": "Infosys"
    }

    lead_response = client.post("/leads", json=lead_payload)
    assert lead_response.status_code == 200

    lead_id = lead_response.json()["id"]

    # Add a sales note
    note_response = client.post(
        f"/leads/{lead_id}/notes",
        json={
            "content": "Rahul is interested in our CRM. "
                       "He requested a product demo."
        }
    )

    assert note_response.status_code == 200

    # Create a saved analysis using mocked Gemini
    analysis_result = {
        "analysis": {
            "summary": "Rahul is interested in our CRM.",
            "intent_level": "high",
            "objections": ["Data migration"],
            "next_action": "Schedule a product demo.",
            "enough_information": True
        },
        "model_name": "gemini-test-model",
        "prompt_version": "analysis_v1",
        "input_tokens": 100,
        "output_tokens": 50,
        "thoughts_tokens": 0,
        "total_tokens": 150,
        "latency_ms": 500
    }

    with patch(
        "services.analysis_service.analyze_lead_notes",
        return_value=analysis_result
    ):
        analysis_response = client.post(
            f"/leads/{lead_id}/analyze"
        )

    assert analysis_response.status_code == 200

    # Mock follow-up generation
    followup_result = {
        "followup": {
            "subject": "Following up on our CRM discussion",
            "body": "Hi Rahul, it was great speaking with you. "
                    "I would be happy to arrange a product demo."
        },
        "model_name": "gemini-test-model",
        "prompt_version": "followup_v1",
        "input_tokens": 120,
        "output_tokens": 60,
        "thoughts_tokens": 0,
        "total_tokens": 180,
        "latency_ms": 600
    }

    with patch(
        "services.analysis_service.generate_followup_draft",
        return_value=followup_result
    ) as mock_gemini:

        response = client.post(
            f"/leads/{lead_id}/followup-draft"
        )

        assert response.status_code == 200

        data = response.json()

        assert data["lead_id"] == lead_id
        assert data["subject"] == followup_result["followup"]["subject"]
        assert data["body"] == followup_result["followup"]["body"]
        assert data["prompt_version"] == "followup_v1"

        mock_gemini.assert_called_once()


def test_analyze_unknown_lead(client):
    with patch(
        "services.analysis_service.analyze_lead_notes"
    ) as mock_gemini:

        response = client.post("/leads/999999/analyze")

        assert response.status_code == 404
        assert response.json()["detail"] == "Lead not found"

        mock_gemini.assert_not_called()


def test_followup_unknown_lead(client):
    with patch(
        "services.analysis_service.generate_followup_draft"
    ) as mock_gemini:

        response = client.post("/leads/999999/followup-draft")

        assert response.status_code == 404
        assert response.json()["detail"] == "Lead not found"

        mock_gemini.assert_not_called()

def test_analyze_lead_quota_exceeded(client):

    # Create a lead
    lead_response = client.post(
        "/leads",
        json={
            "name": "Quota Test User",
            "email": "quota@example.com",
            "company": "Test Company"
        }
    )

    lead_id = lead_response.json()["id"]

    # Add a note
    client.post(
        f"/leads/{lead_id}/notes",
        json={"content": "Interested in our CRM solution."}
    )

    # Simulate quota exhaustion
    with patch(
        "services.analysis_service.check_llm_quota",
        side_effect=LLMQuotaExceeded("LLM quota exceeded")
    ), patch(
        "services.analysis_service.analyze_lead_notes"
    ) as mock_gemini:

        response = client.post(
            f"/leads/{lead_id}/analyze"
        )

        assert response.status_code == 429
        mock_gemini.assert_not_called()

def test_analyze_lead_gemini_failure(client):

    # Create a lead
    lead_response = client.post(
        "/leads",
        json={
            "name": "Failure Test User",
            "email": "failure@example.com",
            "company": "Test Company"
        }
    )

    lead_id = lead_response.json()["id"]

    # Add a note
    client.post(
        f"/leads/{lead_id}/notes",
        json={"content": "Interested in our CRM solution."}
    )

    # Simulate Gemini failure
    with patch(
        "services.analysis_service.analyze_lead_notes",
        side_effect=LLMGenerationError("Simulated Gemini failure")
    ) as mock_gemini:

        response = client.post(
            f"/leads/{lead_id}/analyze"
        )

        assert response.status_code == 503

        assert response.json()["detail"] == (
            "AI service temporarily unavailable"
        )

        mock_gemini.assert_called_once()

def test_analyze_lead_invalid_output(client):

    # Create a lead
    lead_response = client.post(
        "/leads",
        json={
            "name": "Invalid Output User",
            "email": "invalid@example.com",
            "company": "Test Company"
        }
    )

    lead_id = lead_response.json()["id"]

    # Add a note
    client.post(
        f"/leads/{lead_id}/notes",
        json={"content": "Interested in our CRM solution."}
    )

    # Simulate invalid Gemini output
    with patch(
        "services.analysis_service.analyze_lead_notes",
        side_effect=LLMOutputError("Invalid structured output")
    ) as mock_gemini:

        response = client.post(
            f"/leads/{lead_id}/analyze"
        )

        assert response.status_code == 502

        assert response.json()["detail"] == (
            "AI returned invalid output"
        )

        mock_gemini.assert_called_once()

def test_followup_gemini_failure(client):

    # Create a lead
    lead_response = client.post(
        "/leads",
        json={
            "name": "Followup Failure User",
            "email": "followup-failure@example.com",
            "company": "Test Company"
        }
    )

    lead_id = lead_response.json()["id"]

    # Add a note
    client.post(
        f"/leads/{lead_id}/notes",
        json={"content": "Interested in our CRM solution."}
    )

    # Create a saved analysis using mocked Gemini
    analysis_result = {
        "analysis": {
            "summary": "Interested in CRM.",
            "intent_level": "high",
            "objections": [],
            "next_action": "Schedule a demo.",
            "enough_information": True
        },
        "model_name": "gemini-test-model",
        "prompt_version": "analysis_v1",
        "input_tokens": 100,
        "output_tokens": 50,
        "thoughts_tokens": 0,
        "total_tokens": 150,
        "latency_ms": 500
    }

    with patch(
        "services.analysis_service.analyze_lead_notes",
        return_value=analysis_result
    ):
        response = client.post(
            f"/leads/{lead_id}/analyze"
        )

    assert response.status_code == 200

    # Simulate follow-up Gemini failure
    with patch(
        "services.analysis_service.generate_followup_draft",
        side_effect=LLMGenerationError("Simulated Gemini failure")
    ) as mock_gemini:

        response = client.post(
            f"/leads/{lead_id}/followup-draft"
        )

        assert response.status_code == 503

        assert response.json()["detail"] == (
            "Follow-up generation service temporarily unavailable"
        )

        mock_gemini.assert_called_once()

def test_followup_invalid_output(client):

    # Create a lead
    lead_response = client.post(
        "/leads",
        json={
            "name": "Invalid Followup User",
            "email": "invalid-followup@example.com",
            "company": "Test Company"
        }
    )

    lead_id = lead_response.json()["id"]

    # Add a note
    client.post(
        f"/leads/{lead_id}/notes",
        json={"content": "Interested in our CRM solution."}
    )

    # Create saved analysis using mocked Gemini
    analysis_result = {
        "analysis": {
            "summary": "Interested in CRM.",
            "intent_level": "high",
            "objections": [],
            "next_action": "Schedule a demo.",
            "enough_information": True
        },
        "model_name": "gemini-test-model",
        "prompt_version": "analysis_v1",
        "input_tokens": 100,
        "output_tokens": 50,
        "thoughts_tokens": 0,
        "total_tokens": 150,
        "latency_ms": 500
    }

    with patch(
        "services.analysis_service.analyze_lead_notes",
        return_value=analysis_result
    ):
        response = client.post(
            f"/leads/{lead_id}/analyze"
        )

    assert response.status_code == 200

    # Simulate invalid follow-up output
    with patch(
        "services.analysis_service.generate_followup_draft",
        side_effect=LLMOutputError("Invalid follow-up output")
    ) as mock_gemini:

        response = client.post(
            f"/leads/{lead_id}/followup-draft"
        )

        assert response.status_code == 502

        assert response.json()["detail"] == (
            "AI returned invalid follow-up output"
        )

        mock_gemini.assert_called_once()


import pytest
import os


AI_API_KEY = os.getenv("AI_API_KEY")


@pytest.mark.parametrize(
    "endpoint",
    [
        "/leads/1/analyze",
        "/leads/1/analyses",
        "/leads/1/followup-draft",
    ],
)
def test_ai_endpoints_reject_missing_api_key(client, endpoint):
    client.headers.pop("X-API-Key", None)

    response = client.get(endpoint) if endpoint.endswith("/analyses") else client.post(endpoint)

    assert response.status_code == 401


@pytest.mark.parametrize(
    "endpoint",
    [
        "/leads/1/analyze",
        "/leads/1/analyses",
        "/leads/1/followup-draft",
    ],
)
def test_ai_endpoints_reject_wrong_api_key(client, endpoint):
    response = (
        client.get(endpoint, headers={"X-API-Key": "wrong-key"})
        if endpoint.endswith("/analyses")
        else client.post(endpoint, headers={"X-API-Key": "wrong-key"})
    )

    assert response.status_code == 401
