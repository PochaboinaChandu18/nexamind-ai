# AGENTS.md — NexaMind-AI

## Project Purpose

NexaMind AI is a full-stack AI assistant monorepo. It provides a web-based chat interface with multiple assistant modes (general, research, study, coding, document), user authentication, document processing, and optional web search with citations.

**Backend** (`apps/api`): FastAPI + SQLAlchemy 2.0 (async) on PostgreSQL (Neon) with pgvector. JWT RS256 authentication with opaque refresh tokens in HttpOnly cookies. Groq LLM integration. Cloudflare R2 for document storage.

**Frontend** (`apps/web`): React 18 + TypeScript + Vite. Vitest + Testing Library for tests. Zod shared contracts via `packages/shared`.

**Shared** (`packages/shared`): Zod schemas defining the API contract (auth, chat, documents, health) used by both frontend and backend.

This document is the single source of truth for how to work in this repository. It is intentionally narrow: it describes what exists, how to run and test it, and the boundaries of the project. It does not make claims about features that are not implemented, and it does not reference external AI assistant services.

---

## Repository Structure

```
NexaMind-AI/
├── AGENTS.md                  # This file — project documentation for agents
├── README.md                  # User-facing overview and setup
├── PROJECT_STATUS.md          # Development status tracking
├── NEXT_STEPS.md              # Task tracking
├── package.json               # Root npm workspace config (husky, lint-staged, prettier)
├── .eslint.config.js          # ESLint 9 flat config (root/shared/web)
├── .github/workflows/ci.yml   # GitHub Actions CI pipeline
├── apps/
│   ├── api/                   # FastAPI backend (Python 3.12+)
│   │   ├── src/
│   │   │   ├── main.py        # FastAPI app factory, CORS, rate limiting, health
│   │   │   ├── config.py      # Pydantic Settings (env-backed configuration)
│   │   │   ├── database.py    # SQLAlchemy async engine/session
│   │   │   ├── utils/
│   │   │   │   ├── jwt.py     # RS256 JWT create/verify, opaque refresh tokens
│   │   │   │   └── security.py
│   │   │   ├── models/
│   │   │   │   ├── user.py
│   │   │   │   ├── conversation.py
│   │   │   │   ├── document.py
│   │   │   │   └── refresh_token.py
│   │   │   ├── routers/
│   │   │   │   ├── auth.py
│   │   │   │   ├── chat.py
│   │   │   │   └── documents.py
│   │   │   ├── schemas/
│   │   │   │   ├── auth.py
│   │   │   │   ├── chat.py
│   │   │   │   ├── citations.py
│   │   │   │   └── ...
│   │   │   └── services/
│   │   │       ├── llm_client.py
│   │   │       ├── web_search.py
│   │   │       ├── document_upload.py
│   │   │       └── document_processing.py
│   │   ├── tests/             # pytest suite
│   │   ├── pyproject.toml     # Ruff, mypy, pytest config + dependencies
│   │   └── .env.example       # Backend env template
│   └── web/                   # React frontend
│       ├── src/
│       │   ├── App.tsx
│       │   ├── contexts/AuthContext.tsx   # Auth context, HttpOnly refresh tokens
│       │   ├── services/
│       │   │   ├── auth.ts       # Authenticated fetch with token refresh on 401
│       │   │   ├── chat.ts       # Chat API client (send, conversations, files)
│       │   │   └── documents.ts  # Document API client (extract, QA, summarize...)
│       │   ├── components/
│       │   │   ├── Chat.tsx
│       │   │   └── Documents.tsx
│       │   └── ...
│       ├── vite.config.ts     # Vite + Vitest config, @nexamind/shared alias
│       ├── .env.example       # Frontend env template
│       └── package.json
└── packages/
    └── shared/                # Shared Zod schemas (@nexamind/shared)
        ├── src/index.ts       # All schemas + inferred types
        ├── tsconfig.json
        ├── package.json
        └── .env.example
```

---

## Verified Technologies and Versions

| Layer                | Technology                      | Version constraint         |
| -------------------- | ------------------------------- | -------------------------- |
| Runtime (frontend)   | Node.js                         | >= 20.0.0                  |
| Package manager      | npm                             | 10.x                       |
| Runtime (backend)    | Python                          | 3.12+                      |
| Frontend framework   | React                           | ^18.3.1                    |
| Frontend language    | TypeScript                      | ^5.6.3                     |
| Frontend build tool  | Vite                            | ^5.4.10                    |
| Frontend test runner | Vitest                          | ^2.1.4                     |
| Backend framework    | FastAPI                         | >= 0.115.0                 |
| ASGI server          | uvicorn                         | >= 0.30.6                  |
| ORM                  | SQLAlchemy                      | >= 2.0.32 (async, asyncpg) |
| Database             | PostgreSQL (Neon) with pgvector | >= 0.2.5                   |
| Validation           | Pydantic                        | >= 2.8.2                   |
| JWT library          | python-jose[cryptography]       | >= 3.3.0                   |
| Password hashing     | passlib[bcrypt]                 | >= 1.7.4                   |
| Rate limiting        | slowapi                         | >= 0.1.9                   |
| LLM client           | httpx (Groq-compatible)         | >= 0.27.2                  |
| LLM provider         | Groq                            | openai/gpt-oss-120b        |
| Lint (Python)        | Ruff                            | >= 0.5.7                   |
| Lint (JS/TS)         | ESLint                          | ^9.13.0 (flat config)      |
| Format               | Prettier                        | ^3.3.3                     |
| Git hooks            | Husky                           | ^9.1.6                     |
| Lint-staged          | lint-staged                     | ^15.2.10                   |

Authentication: RS256 JWT access tokens (15 min TTL) and opaque refresh tokens (7 days TTL) stored in HttpOnly, Secure, SameSite=None cookies. Refresh-token rotation with replay detection and family revocation. `JWT_ALGORITHM` is enforced to `RS256` only via a Pydantic field validator.

---

## Coding Conventions

### Python (backend)

- Ruff is the linter and formatter. Configured in `apps/api/pyproject.toml` `[tool.ruff]`.
- `line-length = 100`, `target-version = "py312"`.
- Selected rule sets: `E`, `W`, `F`, `I`, `B`, `C4`, `UP`. Ignored: `E501`, `B008`.
- Tests ignore `S101` and `S106`.
- SQLAlchemy 2.0 style: `Mapped[...]`, `mapped_column`, string-quoted forward references (e.g. `Mapped["User"]`) for circular model imports.
- Exception handling: prefer explicit `raise ... from None` where internal exception chaining is suppressed; do not chain exceptions unnecessarily.
- JWT: RS256 only. Access tokens are short-lived JWTs; refresh tokens are opaque random strings (SHA-256 hashed before storage).
- Run from `apps/api/`:
  - `ruff check .` — lint
  - `ruff format --check .` — format check
  - `mypy src` — typecheck
  - `pytest` — run tests

### TypeScript/JavaScript (frontend + shared)

- ESLint 9 flat config in `.eslint.config.js` (object-based plugin config: `reactHooks.configs['recommended-latest']`, `reactRefresh.configs.recommended`).
- Ignores: `dist/`, `node_modules/`, `coverage/`, `.venv/`, `htmlfiles/`, `.eslintrc.cjs`, `vite.config.ts`.
- Prettier formatting via lint-staged on `*.{ts,tsx,js,jsx,json,css,md}`.
- ESLint `--fix` on `*.{js,jsx}`.
- TypeScript strict mode with `noUnusedLocals` and `noUnusedParameters` in shared package.
- Import alias `@/` resolves to `apps/web/src`; `@nexamind/shared` resolves to `packages/shared/src`.
- Run from workspace root or per-workspace:
  - `eslint . --ext ts,tsx --report-unused-disable-directives --max-warnings 0` (web)
  - `tsc --noEmit` (web and shared)
  - `prettier --write` / `prettier --check` (all workspaces)
  - `vitest run` (web)

### Git / commit conventions

- Conventional commits required (e.g. `feat:`, `fix:`, `chore:`). The initial commit message was `feat: initial commit - NexaMind-AI full-stack application`.
- Pre-commit hooks run via Husky + lint-staged: Prettier on staged text files, ESLint on JS, Ruff on Python.
- Do not commit `.env` files or any file containing real secrets. Copy `.env.example` templates locally instead.
- Backup files (`.bak`, `.backup.*`, `*-backup-*`) are untracked and must not be committed.

---

## Commands

Run from the repository root unless noted:

```bash
# Install all workspace dependencies
npm install

# Dev servers
npm run dev:web       # frontend on http://localhost:5173
npm run dev:api       # backend on http://localhost:8000 (uvicorn src.main:app --reload)

# Build
npm run build         # all workspaces
npm run build:web     # frontend (tsc -b && vite build)
npm run build:shared  # shared package (tsc -b)

# Lint
npm run lint          # all workspaces (if present)
npm run lint:web      # ESLint frontend
npm run lint:shared   # ESLint shared

# Format
npm run format        # Prettier --write all workspaces
npm run format:check  # Prettier --check all workspaces

# Typecheck
npm run typecheck     # tsc --noEmit (web + shared)

# Test
npm run test          # all workspaces (if present)
npm run test:web      # vitest run (frontend)
cd apps/api && pytest # backend tests

# Backend-only (from apps/api/)
python -m venv .venv
# Windows: .venv\Scripts\activate   Unix: source .venv/bin/activate
pip install -e .[dev]
ruff check .
ruff format --check .
mypy src
pytest

# Prepare Husky hooks (run once after clone)
npm run prepare  # husky install
```

API docs are available at `/docs` only when `DEBUG=true`. The health endpoint is `GET /health`.

---

## Authentication and Security Requirements

- **Access tokens**: RS256-signed JWT, 15-minute expiry, stored in JavaScript memory only (`window.__access_token__`). Never in `localStorage`, `sessionStorage`, or cookies.
- **Refresh tokens**: opaque random 256-bit tokens (`secrets.token_urlsafe(32)`), stored in HttpOnly, Secure, SameSite=None cookies. SHA-256 digest stored in the database; the raw token is never persisted.
- **Refresh rotation**: on each refresh, a new opaque token is issued and the previous one is revoked. Replay detection revokes the entire token family.
- **Cookie transmission**: all authenticated fetch calls use `credentials: 'include'`.
- **JWT algorithm**: `RS256` enforced at the settings layer. `JWT_PRIVATE_KEY` and `JWT_PUBLIC_KEY` must be full PEM blocks (including headers/footers and newlines).
- **CORS**: credentials mode enabled; origins from `CORS_ORIGINS` (comma-separated or JSON list).
- **Rate limiting**: `slowapi` limiter keyed by remote address; defaults 30 req/min, 1000 req/day.
- **Document upload validation**: extension (`.pdf`, `.docx`, `.txt`), size (10 MB max), filename sanitization, hash computation, preview validation.

Generate RSA keys locally (never commit them):

```bash
openssl genrsa -out private.pem 2048
openssl rsa -in private.pem -pubout -out public.pem
```

Paste full key content into `JWT_PRIVATE_KEY` and `JWT_PUBLIC_KEY` in `apps/api/.env`.

---

## Environment Variable Handling

Each workspace has an `.env.example` template. Copy it to `.env` (backend) or `.env.local` (frontend) and fill in values. Never commit files with real secrets.

**Backend** (`apps/api/.env.example`): `DATABASE_URL`, `JWT_PRIVATE_KEY`, `JWT_PUBLIC_KEY`, `JWT_ALGORITHM=RS256`, `ACCESS_TOKEN_EXPIRE_MINUTES`, `REFRESH_TOKEN_EXPIRE_DAYS`, `GROQ_API_KEY`, `R2_*`, `RATE_LIMIT_*`, `CORS_ORIGINS`, `EMBEDDING_*`.

**Frontend** (`apps/web/.env.example`): `VITE_APP_NAME`, `VITE_APP_VERSION`, `VITE_API_BASE_URL` (default `http://localhost:8000/api/v1`), feature flags `VITE_ENABLE_DOCUMENT_UPLOAD`, `VITE_ENABLE_WEB_SEARCH`, `VITE_ENABLE_VOICE_INPUT`, optional analytics, `VITE_DEBUG`.

**Shared** (`packages/shared/.env.example`): no runtime variables required; compile-time only.

---

## Testing and Linting Procedures

### Backend (Python)

- `cd apps/api && pytest` — runs the full pytest suite (`tests/`).
- Test files: `test_auth.py`, `test_auth_data.py`, `test_chat.py`, `test_chat_data.py`, `test_config.py`, `test_citations.py`, `test_database.py`, `test_documents.py`, `test_document_processing.py`, `test_document_upload.py`, `test_health.py`, `test_jwt.py`, `test_models.py`, `test_security.py`, `test_web_search.py`.
- `conftest.py` provides shared fixtures.
- Lint: `ruff check .` — Format: `ruff format --check .` — Typecheck: `mypy src`.

### Frontend (TypeScript/Vite)

- `npm run test:web` (from root or `apps/web`) — `vitest run` with jsdom environment, globals, setup file `src/test/setup.ts`, includes `src/**/*.{test,spec}.{ts,tsx}`.
- `npm run typecheck:web` — `tsc --noEmit`.
- `npm run lint:web` — ESLint with `--max-warnings 0`.

### Shared

- `npm run lint:shared` — ESLint.
- `npm run typecheck:shared` — `tsc --noEmit`.
- `npm run build:shared` — `tsc -b` (required before frontend tests in CI).

### CI (`apps/.github/workflows/ci.yml`)

Jobs run on push/PR to `main`: lint-and-typecheck, test-frontend, test-backend, build-frontend, build-shared. Backend tests require a PostgreSQL database (Neon) — they are not run without `DATABASE_URL`.

---

## Known Limitations

- **Semantic vector search is not complete.** The embedding model (`sentence-transformers/all-MiniLM-L6-v2`) is configured in `.env.example` but the `sentence_transformers` package is not installed. Document retrieval currently uses keyword-overlap fallback only.
- **ESLint** runs with `@typescript-eslint` packages installed (version ^8.0.0). The lint config uses ESLint 9 flat config.
- **Alembic migrations** are not yet initialized; database schema must be defined first.
- **CI/CD secrets** (Neon DB, JWT keys, Groq API key, R2 credentials) are not configured.
- **Free-tier deployment** (Cloudflare Pages, Render, Neon, Cloudflare R2) is planned but not yet deployed.
- **Frontend integration** for document upload, web search, and citations wiring is present in `apps/web/src/services/` but end-to-end flows should be verified against a running backend.

---

## Project Boundary

- This document describes only what is implemented in the repository. Do not claim features that are not present.
- Do not reference external AI assistant services anywhere in code, docs, or commit messages.
- Do not modify source code or install packages as part of working with this document — it is documentation only.
- Changes to source code, dependencies, or configuration must be made through the normal development workflow, not by editing this file to reflect desired-but-unimplemented behavior.
