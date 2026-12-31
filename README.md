# NexaMind AI

**NexaMind AI** is a full-stack AI assistant monorepo. It provides a web-based chat interface with multiple assistant modes (general, research, study, coding, document), user authentication, document processing, and optional web search with citations.

The backend is built on FastAPI (Python 3.12+) and the frontend on React 18 + TypeScript + Vite. Both share a single Zod contract defined in `packages/shared`.

---

## Table of Contents

1. [Project Overview](#project-overview)
2. [Live Demos](#live-demos)
3. [Features](#features)
4. [Technology Stack](#technology-stack)
5. [Architecture](#architecture)
6. [Repository Structure](#repository-structure)
7. [Local Setup](#local-setup)
8. [Environment Variables](#environment-variables)
9. [Running Tests](#running-tests)
10. [CI/CD Workflow](#cicd-workflow)
11. [Deployment](#deployment)
12. [Current Limitations](#current-limitations)
13. [Future Scope](#future-scope)
14. [License](#license)

---

## Live Demos

| Component          | URL                                               |
| ------------------ | ------------------------------------------------- |
| **Frontend**       | https://nexamind-ai.pages.dev                     |
| **Backend Health** | https://nexamind-ai-ecru.onrender.com/health      |
| **GitHub**         | https://github.com/PochaboinaChandu18/nexamind-ai |

---

## Project Overview

NexaMind AI is designed as a self-hosted, full-stack AI assistant. The backend exposes a REST API (FastAPI) with JWT-based authentication, conversation persistence, document processing, and optional web search. The frontend is a single-page React application that consumes the API and provides a chat UI with multiple assistant modes.

**Project status:** Active development. Core backend features are implemented and tested. Frontend integration for document upload, web search, and citations is in progress. The frontend is deployed and live at https://nexamind-ai.pages.dev. Backend health endpoint available at https://nexamind-ai-ecru.onrender.com/health.

---

## Features

### Implemented and Verified

| Feature                        | Details                                                                                                                                                                                                                   | Status                              |
| ------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------- |
| **Authentication**             | Registration/login with RS256 JWT access tokens (15 min TTL) and opaque refresh tokens (7-day TTL) stored in HttpOnly, Secure, SameSite=None cookies. Refresh-token rotation with replay detection and family revocation. | Implemented & Tested                |
| **Chat**                       | Multi-mode AI assistant (general, research, study, coding, document). Conversation and message persistence with user ownership enforcement. Conversation history retrieval.                                               | Implemented & Tested                |
| **Document Processing**        | Extract text from PDF, DOCX, and TXT files. Chunking with overlap, keyword-based retrieval, document Q&A, summarization, action-item extraction, and task organization.                                                   | Implemented & Tested                |
| **Web Search & Citations**     | Optional DuckDuckGo instant-answer web search with citation metadata attached to chat messages.                                                                                                                           | Implemented & Tested (backend only) |
| **Document Upload Validation** | Extension (.pdf, .docx, .txt), size (10 MB max), filename sanitization, hash computation, preview validation.                                                                                                             | Implemented & Tested                |
| **Health Endpoint**            | `GET /health` checks database connectivity and returns service status.                                                                                                                                                    | Implemented & Tested                |
| **Rate Limiting**              | slowapi limiter keyed by remote address (30 req/min, 1000 req/day default).                                                                                                                                               | Implemented                         |

### Planned / Pending

| Feature                                                         | Status                                    |
| --------------------------------------------------------------- | ----------------------------------------- |
| Frontend integration for document upload, web search, citations | Pending                                   |
| Semantic vector search (pgvector)                               | Pending (keyword-overlap fallback in use) |
| Alembic database migrations                                     | Pending (schema not yet defined)          |
| Free-tier deployment (Cloudflare Pages, Render, Neon, R2)       | Planned, not deployed                     |
| User profile management                                         | Pending                                   |
| Voice input                                                     | Pending (feature flag exists)             |

---

## Technology Stack

### Frontend (`apps/web`)

| Technology      | Version                    |
| --------------- | -------------------------- |
| React           | ^18.3.1                    |
| TypeScript      | ^5.6.3                     |
| Vite            | ^5.4.10                    |
| Vitest          | ^2.1.4                     |
| Testing Library | ^16.0.1                    |
| Zod             | ^3.23.8 (shared contracts) |

### Backend (`apps/api`)

| Technology         | Version                                |
| ------------------ | -------------------------------------- |
| Python             | >= 3.12                                |
| FastAPI            | >= 0.115.0                             |
| SQLAlchemy (async) | >= 2.0.32                              |
| asyncpg            | >= 0.29.0                              |
| pgvector           | >= 0.2.5                               |
| Pydantic           | >= 2.8.2                               |
| python-jose        | >= 3.3.0 (RS256)                       |
| passlib[bcrypt]    | >= 1.7.4                               |
| slowapi            | >= 0.1.9                               |
| httpx              | >= 0.27.2 (Groq-compatible LLM client) |

### Shared (`packages/shared`)

| Technology | Version |
| ---------- | ------- |
| Zod        | ^3.23.8 |
| TypeScript | ^5.6.3  |

### Tooling

| Tool                | Purpose                                    |
| ------------------- | ------------------------------------------ |
| npm workspaces      | Monorepo management                        |
| Husky + lint-staged | Pre-commit hooks (Prettier, ESLint, Ruff)  |
| GitHub Actions      | CI pipeline (lint, typecheck, test, build) |
| Prettier            | Code formatting                            |
| ESLint 9            | Frontend/shared linting                    |
| Ruff                | Python linting and formatting              |
| mypy                | Python type checking                       |

---

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│                    Frontend (React)                      │
│  ┌──────────┐  ┌──────────┐  ┌──────────────────────┐  │
│  │  Auth    │  │   Chat   │  │  Document Components │  │
│  │ Context  │  │ Component│  │  (planned)           │  │
│  └────┬─────┘  └────┬─────┘  └──────────┬───────────┘  │
│       │              │                    │              │
│       └──────────────┴────────────────────┘              │
│                      │ HTTP (credentials: include)       │
└──────────────────────┼──────────────────────────────────┘
                       │
┌──────────────────────┼──────────────────────────────────┐
│              Backend (FastAPI)                           │
│  ┌───────────────────┴───────────────────────────────┐  │
│  │  CORS Middleware (allow_credentials=True)          │  │
│  │  Rate Limiter (slowapi, per-IP)                    │  │
│  └───────────────────┬───────────────────────────────┘  │
│                      │                                   │
│  ┌───────────────────┴───────────────────────────────┐  │
│  │  Routers: /auth, /chat, /documents, /health       │  │
│  └───────────────────┬───────────────────────────────┘  │
│                      │                                   │
│  ┌───────────────────┴───────────────────────────────┐  │
│  │  Services: LLM client (Groq), web search,          │  │
│  │  document processing, document upload validation    │  │
│  └───────────────────┬───────────────────────────────┘  │
│                      │                                   │
│  ┌───────────────────┴───────────────────────────────┐  │
│  │  SQLAlchemy 2.0 (async) + asyncpg                  │  │
│  │  Models: User, Conversation, Message,              │  │
│  │  RefreshToken, Document, DocumentChunk             │  │
│  └───────────────────┬───────────────────────────────┘  │
└──────────────────────┼──────────────────────────────────┘
                       │
          ┌────────────┴────────────┐
          │  PostgreSQL (Neon)      │
          │  with pgvector          │
          └─────────────────────────┘
```

**Authentication flow:**

1. User registers/logs in → receives RS256 JWT access token (memory only) + opaque refresh token (HttpOnly cookie).
2. Access token expires (15 min) → frontend calls `/auth/refresh` → new access token + rotated refresh token.
3. Replay detection: if a revoked refresh token is reused, the entire token family is revoked.
4. Logout → refresh token revoked server-side.

---

## Repository Structure

```
NexaMind-AI/
├── apps/
│   ├── api/                   # FastAPI backend (Python 3.12+)
│   │   ├── src/
│   │   │   ├── main.py        # FastAPI app factory, CORS, rate limiting, health
│   │   │   ├── config.py      # Pydantic Settings (env-backed configuration)
│   │   │   ├── database.py    # SQLAlchemy async engine/session
│   │   │   ├── utils/         # JWT (RS256 + opaque refresh), security
│   │   │   ├── models/        # SQLAlchemy models
│   │   │   ├── routers/       # auth, chat, documents
│   │   │   ├── schemas/       # Pydantic schemas
│   │   │   └── services/      # LLM client, web search, document processing/upload
│   │   ├── tests/             # pytest suite
│   │   ├── pyproject.toml     # Dependencies, Ruff, mypy, pytest config
│   │   └── .env.example       # Backend env template
│   └── web/                   # React frontend
│       ├── src/
│       │   ├── App.tsx
│       │   ├── contexts/      # AuthContext
│       │   ├── services/      # auth, chat, documents API clients
│       │   └── components/    # Chat, Documents
│       ├── vite.config.ts     # Vite + Vitest config
│       └── .env.example       # Frontend env template
├── packages/
│   └── shared/                # Shared Zod schemas (@nexamind/shared)
│       ├── src/index.ts       # All schemas + inferred types
│       └── package.json
├── .github/workflows/         # CI pipeline (ci.yml)
├── package.json               # Root npm workspace config
├── .eslint.config.js          # ESLint 9 flat config
├── AGENTS.md                  # Project documentation for agents
├── PROJECT_STATUS.md          # Development status tracking
├── NEXT_STEPS.md              # Task tracking
└── README.md                  # This file
```

---

## Local Setup

### Prerequisites

- Node.js >= 20.0.0
- npm 10.x
- Python >= 3.12
- PostgreSQL (optional, for database features)

### Install All Dependencies

```bash
npm install
```

### Frontend

```bash
cd apps/web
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
pip install -e .[dev]
cp .env.example .env
# Edit .env with your values (DATABASE_URL, JWT keys, etc.)
uvicorn src.main:app --reload --host 0.0.0.0 --port 8000
```

The API runs on `http://localhost:8000`. API docs are available at `/docs` only when `DEBUG=true`.

### Root Workspace (All at Once)

```bash
npm install        # installs all workspace dependencies
npm run dev:web    # start frontend
npm run dev:api    # start backend
npm run test       # run all tests
npm run typecheck  # TypeScript check (web + shared)
```

---

## Environment Variables

### Backend (`apps/api/.env`)

Copy from `apps/api/.env.example`. Key variables:

| Variable          | Description                            | Example                                                  |
| ----------------- | -------------------------------------- | -------------------------------------------------------- |
| `DATABASE_URL`    | PostgreSQL connection string (asyncpg) | `postgresql+asyncpg://user:pass@localhost:5432/nexamind` |
| `JWT_PRIVATE_KEY` | RSA private key (full PEM)             | See `.env.example`                                       |
| `JWT_PUBLIC_KEY`  | RSA public key (full PEM)              | See `.env.example`                                       |
| `JWT_ALGORITHM`   | Must be `RS256`                        | `RS256`                                                  |
| `GROQ_API_KEY`    | Groq API key for LLM                   | (from console.groq.com)                                  |
| `GROQ_MODEL`      | LLM model name                         | `openai/gpt-oss-120b`                                    |
| `CORS_ORIGINS`    | Allowed origins (comma-separated)      | `http://localhost:5173`                                  |
| `R2_*`            | Cloudflare R2 storage credentials      | See `.env.example`                                       |

Generate RSA keys:

```bash
openssl genrsa -out private.pem 2048
openssl rsa -in private.pem -pubout -out public.pem
```

Paste the full key content (including headers/footers) into `JWT_PRIVATE_KEY` and `JWT_PUBLIC_KEY`.

### Frontend (`apps/web/.env.local`)

Copy from `apps/web/.env.example`. Key variables:

| Variable                      | Description                      | Default                        |
| ----------------------------- | -------------------------------- | ------------------------------ |
| `VITE_API_BASE_URL`           | Backend API base URL             | `http://localhost:8000/api/v1` |
| `VITE_ENABLE_DOCUMENT_UPLOAD` | Enable document upload UI        | `false`                        |
| `VITE_ENABLE_WEB_SEARCH`      | Enable web search UI             | `false`                        |
| `VITE_ENABLE_VOICE_INPUT`     | Enable voice input               | `false`                        |
| `VITE_DEBUG`                  | Debug logging in browser console | `false`                        |

---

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

### Backend Lint & Typecheck

```bash
cd apps/api
ruff check .
ruff format --check .
mypy src
```

---

## CI/CD Workflow

GitHub Actions runs on push/PR to `main`. Five jobs:

1. **Lint & Typecheck** — ESLint (shared + web), TypeScript (shared + web), Prettier format check, Ruff (check + format), mypy
2. **Frontend Tests** — Vitest (depends on lint-and-typecheck)
3. **Backend Tests** — pytest (independent)
4. **Build Frontend** — Vite build + artifact upload (depends on lint-and-typecheck, test-frontend)
5. **Build Shared** — tsc build + artifact upload (depends on lint-and-typecheck)

Backend tests require a PostgreSQL database for full integration but run with SQLite-compatible fixtures where applicable.

---

## Deployment

Free-tier deployment is live:

| Component         | Service                      | Status     |
| ----------------- | ---------------------------- | ---------- |
| Frontend (static) | Cloudflare Pages             | Live       |
| Backend (API)     | Render                       | Live       |
| Database          | Neon (PostgreSQL + pgvector) | Configured |
| File Storage      | Cloudflare R2                | Configured |

The frontend is deployed at https://nexamind-ai.pages.dev and the backend health endpoint is at https://nexamind-ai-ecru.onrender.com/health. Environment configuration templates exist in `.env.example` files for all components.

---

## Current Limitations

- **Semantic vector search is not complete.** The embedding model (`sentence-transformers/all-MiniLM-L6-v2`) is configured in `.env.example` but the `sentence_transformers` package is not installed. Document retrieval currently uses keyword-overlap fallback only.
- **ESLint** runs with `@typescript-eslint` packages installed (version ^8.0.0). The lint config uses ESLint 9 flat config.
- **Alembic migrations** are not yet initialized; database schema must be defined first.
- **CI/CD secrets** (Neon DB, JWT keys, Groq API key, R2 credentials) are not configured in GitHub Actions.
- **Frontend integration** for document upload, web search, and citations is present in `apps/web/src/services/` but end-to-end flows should be verified against a running backend.

---

## Future Scope

- Complete frontend integration for document upload, web search, and citations
- Implement semantic vector search with pgvector and sentence-transformers
- Initialize Alembic migrations for database schema management
- Deploy to free-tier infrastructure (Cloudflare Pages, Render, Neon, R2)
- Add user profile management endpoints
- Implement voice input (frontend feature flag exists)
- Add conversation export and sharing

---

## License

Not specified.
