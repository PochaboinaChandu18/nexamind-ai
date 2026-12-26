# NexaMind AI

NexaMind AI is a full-stack AI assistant monorepo. It provides a web-based chat interface with multiple assistant modes, user authentication, document processing, and optional web search with citations. The backend is built on FastAPI and the frontend on React + TypeScript + Vite.

## Features

- **Authentication**: Registration/login with RS256 JWT access tokens (15 min) and opaque refresh tokens (7 days) stored in HttpOnly, Secure, SameSite=None cookies. Refresh-token rotation with replay detection and family revocation.
- **Chat**: Multi-mode AI assistant (general, research, study, coding, document). Conversation and message persistence with user ownership enforcement.
- **Document Processing**: Extract text from PDF, DOCX, and TXT files. Chunking with overlap, keyword-based retrieval, document Q&A, summarization, action-item extraction, and task organization.
- **Web Search & Citations**: Optional DuckDuckGo instant-answer web search with citation metadata attached to chat messages.
- **Document Upload Validation**: Extension, size, filename sanitization, hash computation, and preview validation.

## Technology Stack

### Frontend (`apps/web`)

- React 18
- TypeScript
- Vite
- Vitest + Testing Library
- Zod (shared contracts)

### Backend (`apps/api`)

- Python 3.x
- FastAPI
- SQLAlchemy 2 (async, asyncpg)
- PostgreSQL (Neon) with pgvector
- Pydantic
- slowapi (rate limiting)
- Groq (OpenAI-compatible LLM client)

### Shared (`packages/shared`)

- Zod schemas for API contracts (auth, chat, documents, health)

### Tooling

- npm workspaces (monorepo)
- Husky + lint-staged (pre-commit hooks)
- GitHub Actions CI
- Prettier, ESLint (frontend), Ruff (Python)

## Repository Structure

```
NexaMind-AI/
├── apps/
│   ├── api/              # FastAPI backend
│   │   ├── src/          # Application source
│   │   ├── tests/        # pytest test suite
│   │   └── .env.example  # Backend env template
│   └── web/              # React frontend
│       ├── src/          # Application source
│       └── .env.example  # Frontend env template
├── packages/
│   └── shared/           # Shared Zod schemas
├── .github/workflows/    # CI pipeline
├── package.json          # Root workspace config
├── PROJECT_STATUS.md     # Development status tracking
└── NEXT_STEPS.md         # Task tracking
```

## Local Setup

### Prerequisites

- Node.js >= 20.0.0
- npm 10.x
- Python 3.x
- PostgreSQL (optional, for database features)

### Frontend

```bash
cd apps/web
npm install
cp .env.example .env.local
# Edit .env.local with your values
npm run dev
```

The frontend dev server runs on `http://localhost:5173`.

### Backend

```bash
cd apps/api
python -m venv .venv
# Activate: .venv\Scripts\activate (Windows) or source .venv/bin/activate (Unix)
pip install -r requirements.txt  # if present; otherwise install dependencies manually
cp .env.example .env
# Edit .env with your values (DATABASE_URL, JWT keys, etc.)
uvicorn src.main:app --reload --host 0.0.0.0 --port 8000
```

The API runs on `http://localhost:8000`. API docs are available at `/docs` only when `DEBUG=true`.

### Root Workspace

```bash
npm install        # installs all workspace dependencies
npm run dev:web    # start frontend
npm run dev:api    # start backend
npm run test       # run all tests
npm run typecheck  # TypeScript check (web + shared)
```

## Environment Configuration

Copy the `.env.example` templates and fill in your values:

- `apps/api/.env.example` — backend (database, JWT keys, Groq, R2, CORS, embeddings)
- `apps/web/.env.example` — frontend (API base URL, feature flags)
- `packages/shared/.env.example` — shared (if applicable)

Generate RSA keys for JWT signing:

```bash
openssl genrsa -out private.pem 2048
openssl rsa -in private.pem -pubout -out public.pem
```

Paste the full key content (including headers/footers) into `JWT_PRIVATE_KEY` and `JWT_PUBLIC_KEY`.

## Running Tests

### Frontend

```bash
npm run test:web
```

### Backend

```bash
cd apps/api
pytest
```

### TypeScript

```bash
npm run typecheck
```

## Known Limitations

- **Semantic vector search is not complete.** The embedding model (`sentence-transformers/all-MiniLM-L6-v2`) is configured in `.env.example` but the `sentence_transformers` package is not installed. Document retrieval currently uses keyword-overlap fallback only.
- **ESLint** cannot run without installing `@typescript-eslint` packages (frontend and shared).
- **Alembic migrations** are not yet initialized; database schema must be defined first.
- **CI/CD secrets** (Neon DB, JWT keys) are not configured.
- **Free-tier deployment** (Cloudflare Pages, Render, Neon, Cloudflare R2) is planned but not yet deployed.
- **Frontend integration** for Day 5 features (web search, citations, document upload) is not yet present in `apps/web/src/`.

## License

Not specified.
