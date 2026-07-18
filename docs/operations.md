# Operations

## Local Stack

```bash
docker compose up --build
```

Services:

- `postgres`: metadata and users.
- `qdrant`: vector index.
- `backend`: FastAPI and Alembic migrations.
- `frontend`: nginx-served React build.

## Initial Administrator

1. Generate separate random values for `RAG_API_SECRET_KEY` and
   `RAG_BOOTSTRAP_ADMIN_TOKEN`.
2. Start the stack and register the first account with the bootstrap token.
3. Confirm the account role is `admin`.
4. Rotate or unset `RAG_BOOTSTRAP_ADMIN_TOKEN` and restart the backend. Existing
   administrators continue to work; the token is never needed for later users.

## Migrations

The backend container runs `alembic upgrade head` at startup. For manual
migration work:

```bash
cd backend
alembic revision --autogenerate -m "change description"
alembic upgrade head
```

## Provider Modes

`mock`
: No network LLM calls. Good for smoke tests and UI demos.

`openai`
: Requires `OPENAI_API_KEY`; uses configured chat and embedding models.

`gemini`
: Requires `GEMINI_API_KEY`; uses configured generateContent and embedding
models.

## Scaling Notes

- Move upload parsing and embedding to a queue when files become large.
- Store raw files in object storage rather than Postgres.
- Add per-tenant Qdrant collections or payload filters for multi-tenant SaaS.
- Add observability around upload duration, embedding latency, retrieval hit rate,
  and answer latency.

## Monitoring

The backend writes structured JSON logs. `llm_requests` records prompt/response
payloads, token usage, estimated cost, latency, provider, success/fail status,
and error text. `audit_logs` records user, document, and chat actions with the
current request id.

Dashboard metrics are exposed through `/api/admin/metrics` for managers and
admins.
