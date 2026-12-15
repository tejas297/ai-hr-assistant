# AI HR Assistant (backend)

FastAPI + RAG service that answers HR policy questions from uploaded PDFs.
Vector search runs on PostgreSQL + pgvector; answers come from Groq.

- API: `POST /chat`, `POST /admin/login`, `POST /admin/upload-document(s)`,
  `POST /admin/upload-zip`, `GET /health`, `GET /metrics`
- Local dev: copy `.env.example` to `.env`, `docker compose up -d postgres`,
  then `uvicorn app.main:app --reload`
- Deploy: see [DEPLOY.md](DEPLOY.md)
