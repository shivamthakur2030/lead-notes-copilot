# Lead Notes Copilot 

**An AI-powered CRM backend that transforms raw sales interaction notes into structured sales intelligence and actionable follow-up drafts.**

Lead Notes Copilot is built with FastAPI, PostgreSQL and Google's Gemini API. It helps sales teams understand customer intent, identify objections, summarize conversations and recommend the next best action.

## Key Features

### CRM Backend
- Full CRUD operations for sales leads.
- Create and retrieve sales interaction notes.
- Search, filtering and pagination.
- Lead and notes analytics.
- PostgreSQL database integration using SQLAlchemy ORM.
- Database migrations using Alembic.

### AI-Powered Sales Intelligence
- Analyze sales notes using Google Gemini.
- Generate structured lead summaries.
- Classify customer buying intent: Low, Medium or High.
- Extract customer objections and sales barriers.
- Recommend actionable next steps.
- Generate personalized follow-up email drafts.
- Validate LLM responses using Pydantic structured outputs.

### Reliability and Observability
- Versioned prompts (analysis_v1 and analysis_v2).
- Structured output validation and repair attempts.
- Provider error classification and retry handling.
- API key authentication for AI endpoints.
- Per-lead daily request limits and rate limiting.
- LLM call logging, including token usage, latency and failures.
- AI usage analytics grouped by endpoint, model and prompt version.

## Reliability & Error Handling

The LLM integration includes several reliability mechanisms to handle provider failures and invalid model responses.

| Mechanism | Implementation |
|---|---|
| Request timeout | 30-second provider timeout |
| Automatic retries | Exponential backoff with jitter |
| Transient errors | Retry configured for HTTP 408, 429 and selected 5xx errors |
| Authentication errors | Classified separately as configuration errors |
| Structured output validation | Gemini JSON output validated using Pydantic |
| Output repair | One additional LLM attempt when generated output fails validation |
| Failure logging | Failed calls recorded in the `llm_calls` table |
| Usage tracking | Token usage, latency, model and prompt version recorded |

**Note:** Provider-level retries and application-level output repair are separate mechanisms. The recorded application attempt count does not necessarily represent every underlying HTTP request.

### Testing and Evaluation
- Automated API and AI-layer tests using Pytest.
- Mocked LLM tests to avoid unnecessary API calls.
- Hand-labeled evaluation dataset containing 18 synthetic sales scenarios.
- Evaluation of buying intent, objection extraction and prompt-injection resistance.
- Comparison of different prompt versions.

## Tech Stack

| Category | Technologies |
|---|---|
| Language | Python |
| Backend | FastAPI |
| Database | PostgreSQL |
| ORM | SQLAlchemy |
| Validation | Pydantic |
| AI / LLM | Google Gemini API |
| Migrations | Alembic |
| Testing | Pytest |
| Containerization | Docker, Docker Compose |
| Version Control | Git, GitHub |

## Architecture

The application follows a layered backend architecture:

1. **API Layer:** FastAPI routes handle incoming requests and authentication.
2. **Service Layer:** Business logic processes leads, notes and AI workflows.
3. **LLM Layer:** Gemini API integration, prompts, structured outputs, validation and error handling.
4. **Database Layer:** PostgreSQL stores leads, notes, AI analyses and LLM usage records.
5. **Evaluation Layer:** Synthetic test cases measure AI output quality across prompt versions.

### AI Analysis Workflow

1. A sales representative adds interaction notes to a lead.
2. The application retrieves and prepares the relevant notes.
3. The notes are passed to the Gemini API with a versioned prompt.
4. Gemini generates structured sales intelligence.
5. Pydantic validates the response.
6. The validated analysis is saved in PostgreSQL.
7. The application can generate a follow-up email draft using the analysis.

## API Endpoints

### Lead Management

| Method | Endpoint | Description |
|---|---|---|
| POST | `/leads` | Create a lead |
| GET | `/leads` | List leads |
| GET | `/leads/{id}` | Retrieve a lead |
| PATCH | `/leads/{id}` | Update a lead |
| DELETE | `/leads/{id}` | Delete a lead |
| POST | `/leads/{id}/notes` | Add a sales note |
| GET | `/leads/{id}/notes` | Retrieve lead notes |

### AI Features

These endpoints require the `X-API-Key` header.

| Method | Endpoint | Description |
|---|---|---|
| POST | `/leads/{id}/analyze` | Analyze sales notes |
| GET | `/leads/{id}/analyses` | Retrieve previous AI analyses |
| POST | `/leads/{id}/followup-draft` | Generate a follow-up email draft |

### Analytics

| Method | Endpoint | Description |
|---|---|---|
| GET | `/analytics/overview` | Overall lead statistics |
| GET | `/analytics/notes-per-lead` | Notes grouped by lead |
| GET | `/analytics/ai-usage` | LLM usage and performance statistics |

The AI usage endpoint requires API key authentication.

## Example AI Analysis

**Input — Sales interaction note:**

> Rahul Sharma from Infosys is interested in our AI-powered CRM. He currently uses HubSpot but struggles with lead prioritization. He has concerns about data migration and integration with existing tools. He requested a product demo and pricing proposal.

**Example structured output:**

```json
{
  "summary": "Rahul from Infosys is interested in the product but has concerns about integration.",
  "intent_level": "high",
  "objections": [
    "Data migration",
    "Integration with existing tools"
  ],
  "next_action": "Schedule a product demo addressing integration concerns.",
  "enough_information": true
}
```

*Illustrative example of the application's structured analysis response.*

## Project Structure

```text
fastapi-learning/
│
├── llm/
│   ├── client.py
│   ├── schemas.py
│   ├── prompts.py
│   ├── exceptions.py
│   └── prompts/
│
├── services/
│   └── analysis_service.py
│
├── routers/
│   └── ai.py
│
├── evals/
│   ├── database.py
│   ├── seed_cases.py
│   ├── run_evals.py
│   └── cases.json
│
├── tests/
│
├── scripts/
├── alembic/
│
├── main.py
├── database.py
├── models.py
├── schemas.py
├── requirements.txt
├── Dockerfile
├── docker-compose.yml
└── README.md
```

## Installation and Setup

### 1. Clone the repository

```bash
git clone YOUR_GITHUB_REPOSITORY_URL
cd fastapi-learning
```

### 2. Create a virtual environment

```bash
python -m venv myenv
```

Activate it on Windows PowerShell:

```powershell
.\myenv\Scripts\Activate.ps1
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

Create a `.env` file in the project root:

```env
DATABASE_URL=your_postgresql_connection_url

GEMINI_API_KEY=your_gemini_api_key
GEMINI_MODEL=your_gemini_model_name

AI_API_KEY=your_application_api_key

EVAL_DATABASE_URL=your_evaluation_database_url
```

`EVAL_DATABASE_URL` is required when running the separate evaluation workflow.

Never commit `.env` files, API keys or database credentials.

### 5. Run database migrations

```bash
alembic upgrade head
```

### 6. Start the application

```bash
uvicorn main:app --reload
```

Access interactive API documentation:

http://127.0.0.1:8000/docs

## Running Tests

Run the automated test suite:

```bash
python -m pytest -v
```

The current test suite contains **36 passing tests**.

LLM tests use mocks so that automated testing does not require live Gemini API calls.

## Running AI Evaluations

The project includes 18 synthetic sales scenarios covering:

- High buying intent.
- Low buying intent.
- Medium buying intent and objections.
- Hinglish and mixed-language notes.
- Prompt injection attempts.
- Insufficient information.
- Contradictory sales notes.

Run evaluations using:

```bash
python -m evals.run_evals
```

To run a smaller batch:

```bash
python -m evals.run_evals --start 0 --limit 3
```

Evaluation results are saved separately for each prompt version.

Evaluation results are currently being completed. Provider availability failures (such as Gemini 503 and 504 responses) are tracked separately from model prediction errors.

## Docker

Build the application:

```bash
docker compose build
```

Start containers:

```bash
docker compose up -d
```

View logs:

```bash
docker compose logs -f api
```

Ensure the required environment variables and database configuration are available to the containers.

## Security Notes

- AI endpoints require an application API key.
- API keys and database credentials are stored in environment variables.
- Customer notes are treated as untrusted input in AI prompts.
- LLM outputs are validated before being used by the application.
- Follow-up emails are generated as drafts only; the application does not send emails automatically.
- Evaluation data uses synthetic sales scenarios.

## Current Project Status

- CRM backend and database integration implemented.
- Gemini API integration implemented.
- Structured AI analysis and follow-up generation implemented.
- Prompt versioning and evaluation framework implemented.
- API authentication and quota controls implemented.
- LLM usage logging and analytics implemented.
- Automated test suite: 36 passing tests.
- Prompt evaluation and deployment: in progress.

## Author

**Shivam**

Built as part of my journey toward becoming an AI Engineer. 