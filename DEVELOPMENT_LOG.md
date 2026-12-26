# DEVELOPMENT_LOG.md

## 2026-12-22 — Phase 0 Started

- **Time**: 22:30 IST
- **Action**: Preflight inspection completed — repository clean, no commits, greenfield
- **Action**: Monorepo folders created: `apps/web`, `apps/api`, `packages/shared`, `tools/`
- **Action**: PROJECT_STATUS.md created
- **Status**: Phase 0 in progress

---

## 2026-12-23 — Phase 0 P0 Corrections Completed

- **Time**: 10:00 IST
- **Action**: Created `packages/shared/src/index.ts` with comprehensive Zod schemas for API contracts (Auth, Chat, Documents, Health)
- **Action**: Created `apps/api/tests/test_config.py` with 15 meaningful configuration validation tests
- **Action**: Created `apps/api/tests/__init__.py`
- **Action**: Created root `package.json` with npm workspaces configuration and lint-staged
- **Action**: Created `.env.example` templates for web, api, and shared packages
- **Action**: Fixed Husky commit-msg regex (100 → 500 char description limit)
- **Action**: Updated GitHub Actions CI to use root workspace, added shared package build/test steps
- **Action**: Added frontend test file `apps/web/src/App.test.tsx`
- **Action**: Updated PROJECT_STATUS.md with completed P0 milestones
- **Action**: Fixed DEVELOPMENT_LOG.md date (2025 → 2026)
- **Status**: Phase 0 P0 complete. Ready for safe validation.

---

## 2026-12-24 — Day 2 Authentication & Security Implementation

- **Time**: 12:00 IST
- **Action**: Created `RefreshToken` SQLAlchemy model (`apps/api/src/models/refresh_token.py`) with `token_hash` (unique SHA-256 hex), `family_id`, indices, and cascade delete.
- **Action**: Updated JWT utility (`apps/api/src/utils/jwt.py`) with `generate_opaque_refresh_token()` (256-bit entropy) and `hash_refresh_token()`, marking legacy JWT refresh token functions as deprecated.
- **Action**: Refactored authentication router (`apps/api/src/routers/auth.py`) for stateful refresh token rotation, replay detection (revoking family upon invalid token reuse), and row-level locking (`SELECT ... FOR UPDATE`).
- **Action**: Created Pydantic request validation schemas (`apps/api/src/schemas/auth.py`) with explicit UTF-8 72-byte password length checks to prevent bcrypt truncation.
- **Action**: Aligned shared TypeScript Zod contracts (`packages/shared/src/index.ts`) for authentication requests (`RegisterRequestSchema`, `LoginRequestSchema`).
- **Action**: Added `/auth/logout` endpoint for explicit token invalidation.
- **Action**: Added unit tests for opaque token generation and hashing (`apps/api/tests/test_jwt.py`).
- **Status**: Day 2 Authentication & Security implementation complete. Static corrections applied. Runtime tests and frontend integration verification pending.

## 2026-12-24: Refresh Concurrency Behavior Documentation

### Finding

The refresh token rotation replay detection intentionally revokes the entire token
family when detecting a revoked token. Concurrent refresh requests with the same
token trigger this behavior.

### Specific Impact

When Request A rotates successfully and Request B (same original token) detects
the revoked token, Request B's family revocation UPDATE will revoke Request A's
newly created replacement token. This requires re-authentication.

### Action Items

1. ✅ Document as intentional (strict) behavior in auth.py docstring
2. ✅ Document in PROJECT_STATUS.md known behaviors
3. ⏳ Plan frontend single-flight pattern (Day 3)
4. ⏳ Implement and run runtime tests

---

## 2026-12-26 — Day 3 Authentication Integration & Verification

- **Time**: Session continued after 30-minute pause

### Authentication Integration

- ✅ Added session expired error handling in AuthContext: "Session expired. Please log in to continue."
- ✅ Implemented `resetAuthState()` function for test isolation in AuthContext.tsx
- ✅ Implemented `refreshPromise` singleton pattern in AuthContext.tsx for single-flight refresh coordination
- ✅ Implemented `refreshPromise` singleton pattern in services/auth.ts for API-level coordination
- ✅ Verified HttpOnly cookie security - refresh tokens never exposed to JavaScript
- ✅ Verified CORS configuration with credentials support

### Frontend Fixes

- ✅ Fixed App.test.tsx: `waitFor` import from `@testing-library/react`
- ✅ Added `afterEach` cleanup with `resetAuthState()` call
- ✅ Fixed unused `login` variable in App.tsx
- ✅ Fixed `global` not found by using `globalThis` instead
- ✅ Resolved TS6305 error by removing `vite.config.ts` from tsconfig.json include

### Test Results

- Frontend: **11/11 tests passing**
- Backend: **157/157 tests passing** (5 pre-existing test_database.py failures fixed)
  - Fixed `test_get_db_rollbacks_on_error`: Added missing `await` to `athrow()` call
  - Root cause: Python 3.12's async generator `athrow()` returns an awaitable that must be awaited
- Shared: TypeScript check passes

### Configuration Updates

- ✅ Updated vitest.config.ts with jsdom environment, globals: true, setupFiles, correct include paths
- ✅ Fixed TextEncoder/Blob compatibility using Buffer fallback in shared package
- ✅ Fixed Zod generic type `ApiResponse<T>` to explicit interface type

### Known Issues (Pre-existing, Not Fixed)

- ESLint 9 flat config cannot complete due to missing @typescript-eslint packages
- Alembic migrations not yet initialized (pending schema definition)
- CI/CD secrets not configured (Neondb, JWT keys)

### Hours Invested

~4 hours on verification and documentation updates

### Status: Day 3 complete. Ready for final documentation and report.

---

## 2026-12-26 — Day 5 Verification (Web Search, Citations, Document Upload)

### Verification Scope

- Web Search client (`src/services/web_search.py`) — DuckDuckGo instant answer API, stdlib only
- Citation schemas (`src/schemas/citations.py`) — CitationMetadata, CitedText, ChatMessageWithCitations, CitationSummary
- Document upload validation (`src/services/document_upload.py`) — extension, size, filename sanitization, hash, preview
- Chat endpoint integration (`src/routers/chat.py`) — web search, citations, document upload all wired into chat flow
- Frontend integration — NOT present; no Day 5 feature references in `apps/web/src/`

### Test Count Reconciliation

- Reported (historical): Web Search 13, Citations 18, Document Upload 29, Chat 17 = 77
- Actual collected (verified): Web Search 14, Citations 15, Document Upload 29, Chat 17 = 75
- Combined run: 75 passed, 0 failed
- Discrepancy: Historical counts for Web Search (13 vs 14) and Citations (18 vs 15) were inaccurate; actual collection matches the combined run exactly. No tests were missing or skipped.

### Test Results

- `tests/test_web_search.py`: 14 collected, 14 passed
- `tests/test_citations.py`: 15 collected, 15 passed
- `tests/test_document_upload.py`: 29 collected, 29 passed
- `tests/test_chat.py`: 17 collected, 17 passed
- Total: 75 passed, 0 failed, 0 skipped

### Warnings

- StarletteDeprecationWarning: httpx with starlette.testclient deprecated (environmental, not a Day 5 issue)
- RuntimeWarning: coroutine never awaited in test_chat_llm_error_returns_502 (pre-existing, harmless mock artifact)

### Feature Integration Status

- Web Search: ✅ Integrated in chat.py (get_web_search_client, search invocation)
- Citations: ✅ Integrated (CitationMetadata, to_dict, reconstruction in message retrieval)
- Document Upload: ✅ Integrated (DocumentUploadValidator, quick_validate_upload in chat flow)
- Frontend: ❌ Not integrated — no Day 5 feature code in apps/web/src/

### Status: Day 5 verification complete. Frontend integration for Day 5 features pending.
