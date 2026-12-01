# AI CCM Composition Prototype

An AI-assisted Customer Communication Management (CCM) composition tool. It takes a PDF template, master data and business rules, and produces personalized documents such as statements, policy documents, renewal notices and invoices.

## Tech stack

- **Backend:** FastAPI, Uvicorn, SQLAlchemy (SQLite by default), Pydantic v2
- **AI:** OpenAI API, with a PII masking guardrail on AI-assisted business rule suggestions
- **PDF processing:** PyMuPDF, pandas
- **Frontend:** React 18, TypeScript, Vite, Axios

## How it works: step by step

The app guides a user through an eight-step workflow, from raw data to approved documents.

1. **Master Data Upload.** Upload the master data file. The app extracts its schema and a data dictionary.
2. **Template PDF Upload.** Upload a sample PDF. The app extracts its placeholders and layout with PyMuPDF.
3. **AI Field Mapping.** The OpenAI model maps the PDF placeholders to fields in the data schema. You review and confirm the mapping.
4. **Business Rules Configuration.** Define conditional logic, calculations and formatting rules. The AI can suggest rules, with PII masked before anything is sent to the model.
5. **Data Validation.** Validate the sample data against the schema and business rules.
6. **Composition Configuration.** Set the paper size, fonts, page breaks and output options.
7. **Execute Composition.** Generate the documents as a job and follow its progress through the job status endpoint.
8. **QA & Validation.** Validate the generated documents and approve them for delivery.

Each step maps to a REST endpoint group under `/api/v1`: master data, template PDF, field mapping, business rules, data validation, composition config, composition and QA.

## Project layout

```
backend/
  app/
    api/v1/       REST endpoints (mounted at /api/v1)
    services/     composition, field mapping, business rules, PDF extraction/generation, validation, QA
    schemas/      Pydantic models
    models/       SQLAlchemy models
    utils/        prompts, PII guardrail, formatting, PDF helpers
  requirements.txt
frontend/
  src/            React app (components, api client, types)
samples/          sample template PDF, master data, business rules and data
```

## Getting started

### Prerequisites

- Python 3.10+
- Node.js 18+
- An OpenAI API key (for the AI-assisted features)

### Backend

```bash
cd backend
python -m venv venv
venv\Scripts\activate          # Windows; use `source venv/bin/activate` on macOS/Linux
pip install -r requirements.txt
```

Create `backend/.env`:

```
OPENAI_API_KEY=your-key
APP_AUTH_USERNAME=admin
APP_AUTH_PASSWORD=choose-a-password
# Optional, defaults shown
DATABASE_URL=sqlite:///./ccm.db
STORAGE_PATH=./storage
CORS_ORIGINS=http://localhost:5173
LOG_LEVEL=INFO
```

Run the server:

```bash
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Interactive API docs are at http://127.0.0.1:8000/docs.

### Frontend

```bash
cd frontend
npm install
npm run dev
```

The app is served at http://localhost:5173. Vite proxies `/api` and `/files` to the backend on port 8000.

To build for production: `npm run build`.

## Sample data

The `samples/` folder contains a sample PDF template (`Sample_template.pdf`), master data, business rules and sample data you can use to try the workflow.

## Configuration

Settings are read from environment variables or `backend/.env`. See `backend/app/config.py` for the full list.

`backend/.env`, the SQLite database and uploaded storage are git-ignored and are never committed.
