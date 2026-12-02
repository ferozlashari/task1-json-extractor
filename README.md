# Task 1: Structured LLM Prompt Pipeline & JSON Extractor

Full-stack app: **Next.js** frontend + **FastAPI** backend.

Paste unstructured invoice or resume text and get back JSON that is strictly validated.

## How it works
1. **Pydantic schemas** (`Invoice`, `Resume`) define exactly what valid output looks like.
2. A **parameterized prompt template** fills in the document type, schema, a few-shot example and your text.
3. The backend calls **Gemini** (`google-generativeai`) or **OpenAI** and asks for JSON only.
4. Pydantic validates the reply. If it is invalid, the error is sent back to the model and it retries (up to 3 times).

## API
- `POST /api/extract`  body: `{ "doc_type": "invoice|resume", "provider": "gemini|openai", "text": "..." }`
- `GET /api/samples`, `GET /api/health`

You can also run the logic without the web app: `cd backend && python extractor.py invoice gemini`

## Run it (two terminals)

Needs Python 3.10–3.12 and Node.js 18+.

**1. Backend (FastAPI, port 8000)**
```bash
cd backend
python -m venv venv
venv\Scripts\activate            # Windows   (Mac/Linux: source venv/bin/activate)
pip install -r requirements.txt
copy .env.example .env           # Mac/Linux: cp .env.example .env  -> then add your API key
uvicorn main:app --reload --port 8000
```

**2. Frontend (Next.js, port 3000)**
```bash
cd frontend
npm install
npm run dev
```
Open http://localhost:3000. Interactive API docs: http://localhost:8000/docs

If the page says it cannot reach the backend, check that terminal 1 is running and shows no errors.
