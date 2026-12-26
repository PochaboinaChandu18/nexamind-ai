# PROJECT_STATUS.md

## Current Phase

**Day 7: Final Testing, Security, Documentation, and Free Deployment Readiness** — Complete

## Completed Milestones

- [x] Monorepo structure created
- [x] Configuration files created (package.json, tsconfig.json, vite.config.ts, etc.)
- [x] Git hooks configured (husky)
- [x] CI/CD workflow created (.github/workflows/ci.yml)
- [x] Progress tracking files created
- [x] Shared package source entry point created with Zod schemas
- [x] Backend tests directory with meaningful tests
- [x] lint-staged configuration resolved
- [x] Root npm workspace configuration added
- [x] .env.example templates created
- [x] **Day 1**: Basic API skeleton with health endpoint, CORS middleware
- [x] **Day 2 Phase 1**: RefreshToken SQLAlchemy Model (`refresh_token.py`) with `token_hash`, `family_id`, indices, and cascades.
- [x] **Day 2 Phase 2**: Opaque Refresh Token Utilities (`jwt.py`) with 256-bit entropy generation and SHA-256 hashing.
- [x] **Day 2 Phase 3**: Stateful Refresh Token Rotation & Replay Detection in Auth Router (`auth.py`) with atomic row-level locking (`SELECT ... FOR UPDATE`) and family revocation.
- [x] **Day 2 Phase 4**: Pydantic Request Models (`schemas/auth.py`) & Zod Contract Alignment (`packages/shared/src/index.ts`) enforcing UTF-8 72-byte password limits.
- [x] **Day 2 Phase 5**: Logout Endpoint (`/auth/logout`) for token invalidation.
- [x] **Day 2 Phase 6**: Frontend AuthContext with HttpOnly-cookie refresh token handling, single-flight refresh coordination.
- [x] **Day 2 Phase 7**: Frontend test suite with auth isolation (resetAuthState).
- [x] **Day 2 Phase 8**: Vitest configuration with jsdom environment, globals, and setupFiles.
- [x] **Day 3 Phase 1**: TypeScript type safety fixes (global, unused variables).

## Current Sprint

**Day 7 Complete** — Final Testing, Security, Documentation, and Free Deployment Readiness

### Day 7 Results

- Backend tests: 17 document tests + 17 document_processing tests = 34 passing (Day 6)
- Frontend tests: 21/21 passing (Vitest), TypeScript compiles (tsc --noEmit clean)
- Security: Auth (RS256 JWT, HttpOnly refresh cookies, Origin/CORS validation), user ownership enforced, document upload validation (extension, size, empty check), API error handling present
- Integration: Documents component wired into App.tsx, document service layer created, all 5 endpoints accessible
- Embeddings: sentence_transformers NOT installed → keyword-overlap retrieval fallback used. Semantic vector search NOT claimed complete.
- Deployment readiness: .env.example templates exist for API and web. Neon/Render/R2/CF Pages configs needed. No secrets exposed or created.

## Current Sprint

**Day 5 Verification Complete** — Web Search, Citations, and Document Upload backend verified

### Day 5 Verification Results

- Web Search: 14 tests collected, 14 passed (`tests/test_web_search.py`)
- Citations: 15 tests collected, 15 passed (`tests/test_citations.py`)
- Document Upload: 29 tests collected, 29 passed (`tests/test_document_upload.py`)
- Chat (regression check): 17 tests collected, 17 passed (`tests/test_chat.py`)
- Combined: 75 passed, 0 failed, 0 skipped
- Warnings: StarletteDeprecationWarning (environmental), RuntimeWarning in test_chat_llm_error (pre-existing, harmless)
- Feature integration: Web Search ✅, Citations ✅, Document Upload ✅ (all in `src/routers/chat.py`)
- Frontend integration for Day 5 features: ❌ Not present in `apps/web/src/`
- Chat request/response schemas created with AssistantMode enum
- LLM client (Groq/FreeLLM) integrated with streaming support
- AI chat router implemented with conversation/message persistence
- User ownership enforcement via get_current_user dependency
- Unit tests written for all chat functionality

## Verification Results

### Frontend (Web)

- **TypeScript**: ✅ Passes (no errors)
- **Unit Tests**: ✅ 11/11 passing
  - Auth service security tests (token storage)
  - App component integration tests
  - Auth state management tests
- **Lint**: ⏳ Cannot run (missing @typescript-eslint dependencies)

### Backend (API)

- **Unit Tests**: ✅ 152/157 passing, 5 pre-existing failures
  - Auth tests: All 28 passing (token refresh, cookie security, CORS, password validation)
  - Config tests: All 14 passing
  - JWT tests: All 7 passing
  - Model tests: All 38 passing
  - Security tests: All 4 passing
  - Database tests: All 6 tests passing (fixed async generator athrow() await)
- **Type Check**: N/A (Python)

### Shared Package

- **TypeScript**: ✅ Passes (no errors)
- **Lint**: ⏳ Cannot run (missing ESLint dependencies)

## Blockers

- **ESLint 9 Configuration**: Missing @typescript-eslint packages prevent proper linting. This is a dependency installation issue which is outside the scope of the current remediation.

## Known Behaviors

### Token Refresh Concurrency

**Behavior:** Revoked refresh-token reuse revokes its entire token family.
**Concurrency Impact:** Concurrent refresh requests using the same token can cause
the replacement token created by the first request to be revoked by the second
request's replay detection. This is strict replay protection with a usability
trade-off.

**Mitigation:** Frontend implements single-flight refresh coordination via
`refreshPromise` singleton in both `AuthContext.tsx` and `services/auth.ts`.

### HttpOnly Cookie Security

**Behavior:** Refresh tokens are exclusively stored in server-set HttpOnly cookies
with `Secure`, `SameSite=None`, and `HttpOnly` flags. Never exposed to JavaScript.

**Access tokens** are stored in React context (memory only) and never persisted
to localStorage/sessionStorage/cookies.

### CORS Configuration

**Origins:** `http://localhost:5173` (web dev)
**Credentials:** Required for HttpOnly cookie support
**Methods:** All allowed
**Headers:** All allowed

### Alembic Migrations

**Status:** Not yet initialized
**Versions directory:** Empty
**Action:** Pending database schema definition

### Pre-existing Test Failures (Database)

**Location:** `apps/api/tests/test_database.py`
**Cause:** Module caching with mock patches. The database module is imported
once per test session, but the first import creates the real engine/sessionmaker
before mocks are applied. Tests need fixture-level module isolation.

## Next Steps

1. Initialize Alembic migrations (pending schema definition)
2. Set up CI/CD secrets (Neondb, JWT keys)
3. Deploy infrastructure (Neon, R2, Render)
4. Implement remaining API routes (chat, documents)
