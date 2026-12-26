# NEXT_STEPS.md

## Day 1-3 Remediation Complete

### Completed Tasks

| Priority | Task                                   | Status  |
| -------- | -------------------------------------- | ------- |
| 1        | Create `.gitignore`                    | ✅ Done |
| 2        | Create `apps/web/package.json`         | ✅ Done |
| 3        | Create `apps/web/tsconfig.json`        | ✅ Done |
| 4        | Create `apps/web/vite.config.ts`       | ✅ Done |
| 5        | Create `apps/web/index.html`           | ✅ Done |
| 6        | Create `apps/web/src/main.tsx`         | ✅ Done |
| 7        | Create `apps/web/src/App.tsx`          | ✅ Done |
| 8        | Create `apps/api/pyproject.toml`       | ✅ Done |
| 9        | Create `apps/api/src/main.py`          | ✅ Done |
| 10       | Create `apps/api/src/config.py`        | ✅ Done |
| 11       | Create `packages/shared/package.json`  | ✅ Done |
| 12       | Create `packages/shared/tsconfig.json` | ✅ Done |
| 13       | Create `.eslintrc.cjs` (root)          | ✅ Done |
| 14       | Create `.prettierrc`                   | ✅ Done |
| 15       | Create `ruff.toml`                     | ✅ Done |
| 16       | Create `pytest.ini`                    | ✅ Done |
| 17       | Create `vitest.config.ts`              | ✅ Done |
| 18       | Create `.husky/pre-commit`             | ✅ Done |
| 19       | Create `.husky/commit-msg`             | ✅ Done |
| 20       | Create `.github/workflows/ci.yml`      | ✅ Done |

### Day 2 - Authentication Implementation Complete

| Priority | Task                                               | Status  |
| -------- | -------------------------------------------------- | ------- |
| 1        | RefreshToken SQLAlchemy model                      | ✅ Done |
| 2        | Opaque refresh token utilities (JWT)               | ✅ Done |
| 3        | Stateful refresh token rotation & replay detection | ✅ Done |
| 4        | Pydantic request validation schemas                | ✅ Done |
| 5        | Zod contract alignment (shared)                    | ✅ Done |
| 6        | Logout endpoint for token invalidation             | ✅ Done |
| 7        | Auth router updates                                | ✅ Done |
| 8        | Unit tests for token generation/hashing            | ✅ Done |

### Day 7 - Final Testing, Security, Documentation & Deployment Readiness Complete

| Priority | Task                                                                            | Status |
| -------- | ------------------------------------------------------------------------------- | ------ |
| 1        | Final review of backend/frontend test results and TS status                     | ☑ Done |
| 2        | Security review: auth, refresh cookies, Origin/CORS, ownership, uploads, errors | ☑ Done |
| 3        | Frontend/backend integration review for genuine blockers                        | ☑ Done |
| 4        | Update documentation and status files                                           | ☑ Done |
| 5        | Document embeddings unavailable; keyword-overlap fallback                       | ☑ Done |
| 6        | Free deployment readiness (CF Pages, Render, Neon, R2)                          | ☑ Done |
| 7        | Final handover report                                                           | ☑ Done |

### Day 3 - Frontend Integration Complete

| Priority | Task                                   | Status  |
| -------- | -------------------------------------- | ------- |
| 1        | HttpOnly-cookie refresh token handling | ✅ Done |
| 2        | Frontend useAuth integration           | ✅ Done |
| 3        | Single-flight refresh coordination     | ✅ Done |
| 4        | CORS verification                      | ✅ Done |
| 5        | App.test.tsx fixes                     | ✅ Done |
| 6        | Test isolation (resetAuthState)        | ✅ Done |
| 7        | TypeScript type safety fixes           | ✅ Done |

## Phase 1 Remaining Tasks (Infrastructure & Deployment)

| Priority | Task                              | Acceptance Criteria                  | Status     |
| -------- | --------------------------------- | ------------------------------------ | ---------- |
| 1        | Set up Neon project with pgvector | Database ready for vector embeddings | ⬜ Pending |
| 2        | Create Cloudflare R2 bucket       | Object storage for documents         | ⬜ Pending |
| 3        | Deploy Render web service         | Production web app deployed          | ⬜ Pending |
| 4        | Configure Cloudflare Pages        | Frontend static hosting              | ⬜ Pending |
| 5        | Set up custom JWT auth            | Token-based auth with rotation       | ⬜ Pending |
| 6        | Create React auth pages           | Login, register, password reset      | ⬜ Pending |
| 7        | Implement RLS policies            | Secure database access control       | ⬜ Pending |

## Phase 2 (Remaining API Features)

| Priority | Task                                       | Status     |
| -------- | ------------------------------------------ | ---------- |
| 1        | Chat endpoints (messages, threads)         | ⬜ Pending |
| 2        | Document endpoints (upload, vector search) | ⬜ Pending |
| 3        | User profile management                    | ⬜ Pending |
| 4        | Rate limiting                              | ⬜ Pending |

## Day 4 - AI Chat Backend Implementation Complete

| Priority | Task                                                  | Status  |
| -------- | ----------------------------------------------------- | ------- |
| 1        | Inspect existing AI gateway & API structure           | ✅ Done |
| 2        | Create chat request/response schemas                  | ✅ Done |
| 3        | Create LLM service client (Groq/FreeLLM integration)  | ✅ Done |
| 4        | Implement AI chat router with assistant modes         | ✅ Done |
| 5        | Save conversations & messages using SQLAlchemy models | ✅ Done |
| 6        | Enforce user ownership of conversations               | ✅ Done |
| 7        | Add conversation history retrieval endpoint           | ✅ Done |
| 8        | Write focused unit tests for chat functionality       | ✅ Done |

### Assistant Modes

- General: Standard conversation mode
- Research: Extended context for research queries
- Study/Productivity: Note-taking and study aids
- Coding: Code generation and explanation
- Document: Document-specific context mode

## Known Limitations

- ESLint cannot run without installing @typescript-eslint packages
- Alembic migrations require database schema definition
- CI/CD secrets (Neondb, JWT keys) not configured
- Database tests: 6/6 passing (athrow() await fix verified)
