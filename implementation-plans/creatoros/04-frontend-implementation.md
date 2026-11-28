# 04 - Frontend Implementation Plan

## 1. Objective

Design and specify the React + Vite + TypeScript editorial workspace (`frontend/`) aligned with `creatoros-implementation-docs/frontend/frontend-design.md`, providing an intuitive, keyboard-accessible, autosaving personal studio for idea intake, research verification, independent content editing, carousel building, approval gating, publishing, and analytics.

---

## 2. Existing Implementation Analysis

- No `frontend/` directory, `package.json`, or UI component library exists in `D:\AI Content Generator`.
- Node.js `v22.13.1` and `pnpm 9.15.0` are available on the workstation.
- Note from host runtime check: `pnpm` emitted an `EPERM` warning reading `C:\Users\vrajc\.npmrc` inside the restricted sandbox; package installs on Windows should run cleanly outside sandbox when Phase 1 begins.

---

## 3. Required Changes

Create `frontend/` from scratch using React 18/19, Vite, TypeScript (strict mode), Tailwind CSS, accessible headless primitives (Radix UI / shadcn-style local components), TanStack Query v5, React Router, React Hook Form + Zod, and minimal Zustand (strictly for cross-screen UI preferences like active sidebar/studio layout).

---

## 4. Proposed Implementation

### 4.1 Directory Structure

```text
frontend/
├── package.json
├── tsconfig.json
├── vite.config.ts
├── tailwind.config.ts
└── src/
    ├── main.tsx
    ├── app/
    │   ├── router.tsx                 # 10 primary routes + project workspace route
    │   ├── providers.tsx              # QueryClientProvider, AuthProvider, ToastProvider
    │   └── layout/AppShell.tsx        # Sidebar navigation, quick-create modal, job status pill
    ├── components/
    │   ├── ui/                        # Accessible primitives (Button, Dialog, Tabs, Badge, Alert, Drawer)
    │   ├── editor/                    # Canonical Markdown editor (CodeMirror 6 or MDEditor + toolbar), section regen trigger
    │   ├── preview/                   # Sanitized Markdown/HTML preview (remark/rehype + DOMPurify), LinkedIn & Blog preview frames
    │   ├── media/                     # R2 presigned uploader, aspect-ratio previewer, crop guide overlay
    │   └── feedback/                  # Quality warnings banner, claim verification badge, autosave conflict modal
    ├── features/
    │   ├── dashboard/                 # Inbox count, review queue, approved, scheduled, published, failed jobs, quick create
    │   ├── ideas/                     # Idea Inbox, duplicate input warning, convert-to-project flow
    │   ├── research/                  # Research job progress, sources list, claim table (verified/unverified toggle), Master Brief editor
    │   ├── content-studio/            # Project workspace with LinkedIn, Portfolio, External tabs + version history + approval modal
    │   ├── content-library/           # Search/filter across all variants, semantic/exact duplicate indicator
    │   ├── calendar/                  # Publishing Calendar (scheduled & published timeline)
    │   ├── media-library/             # Project & global asset browser
    │   ├── analytics/                 # Overview charts, per-variant metrics, manual metric entry, recommendations
    │   ├── writing-profile/           # Persona/tone editor, approved writing samples manager, AI-proposed profile diff review
    │   └── integrations/              # Destination setup, capability badges, connection test button
    ├── services/
    │   ├── apiClient.ts               # Fetch/Axios wrapper with Bearer JWT, refresh handling, error normalization
    │   └── queries/                   # Typed TanStack Query hooks + polling for active jobs
    ├── hooks/                         # useAutosave (debounced + expected_version), useJobPolling
    ├── schemas/                       # Zod schemas mirroring backend Pydantic contracts
    ├── stores/                        # Minimal Zustand store (theme, sidebar state, active studio tab)
    └── types/                         # Generated or synced OpenAPI TypeScript interfaces
```

### 4.2 Core UX & State Flows

1. **Autosave with Optimistic Locking**:
   - Content Studio tracks `current_version` from the server.
   - Edits debounce (e.g., 1500ms) and send `PATCH /api/v1/variants/{id}` with `expected_version`.
   - Visible status indicator: `Saved` / `Saving...` / `Unsaved changes` / `Conflict detected (409)`.
   - Editing an `approved` variant displays a clear warning banner before mutation: *"Editing will create a new version and require re-approval."*
2. **Job Progress Polling**:
   - Triggering Research, Brief Generation, Variant Generation, or PDF Export returns `202 Accepted` with `job_id`.
   - `useJobPolling` polls `GET /api/v1/jobs/{job_id}` every 2s while `queued`/`running`, then invalidates the relevant TanStack Query keys (`project`, `research`, `variants`, `media`).
3. **Content Studio Three-Tab Architecture**:
   - **LinkedIn Tab**: Format selector badge (`text` / `image` / `carousel`), 3 alternative hooks picker, body caption editor, hashtag chips, slide deck editor (reorder, edit copy, regenerate single slide, export PDF), realistic LinkedIn mobile/desktop card preview.
   - **Portfolio Tab**: Canonical Markdown editor, SEO title/slug/meta description/excerpt/tags panel, internal-link suggestions drawer, featured image selector, Payload CMS preview link when drafted.
   - **External Tab**: Sub-selector per target (`devto`, `hashnode`, `medium`, `dailydotdev`), explicit capability matrix banner (e.g., Medium shows *"Manual Export Only"*), canonical URL field pointing to portfolio article, platform tag validator (e.g., DEV.to max 4 tags).
4. **Approval Gate Modal**:
   - Lists deterministic quality checks & unresolved/unverified claims.
   - Requires explicit checkbox acknowledgement if advisory warnings exist.
   - Binds approval to `current_version_id`.

---

## 5. Files/Modules Expected to Be Created or Modified

- `frontend/package.json`, `frontend/vite.config.ts`, `frontend/tsconfig.json`, `frontend/tailwind.config.ts`, `frontend/index.html`
- `frontend/src/**/*` as mapped in §4.1.

---

## 6. API and Database Dependencies

- Consumes all `/api/v1/*` endpoints defined in `03-backend-implementation.md`.
- Uses presigned R2 PUT URLs returned by `POST /api/v1/media/upload-url` for direct browser-to-storage uploads (never routing large binary uploads through FastAPI memory unnecessarily, while completing metadata verification via `POST /api/v1/media/complete-upload`).

---

## 7. Security Considerations

- **No Secrets in Bundle**: Never put API keys, `APP_SECRET_KEY`, or R2 secret keys in `.env` `VITE_*` variables.
- **XSS Prevention**: All Markdown-to-HTML previews must sanitize rendered HTML using `DOMPurify` (or strict `rehype-sanitize` without `dangerouslySetInnerHTML` on raw HTML).
- **Auth Token Storage**: Prefer `HttpOnly` cookies or memory-held short-lived access token + secure refresh mechanism; protect routes with `ProtectedRoute` while recognizing backend remains the security boundary.

---

## 8. Testing Considerations & Requirements

- **Component & Hook Tests (`vitest` + `@testing-library/react` + `msw`)**:
  - Autosave debouncing and `409 Conflict` recovery UI.
  - Approval modal warning acknowledgement flow.
  - Carousel slide reordering and state updates.
  - Capability-aware External tab (e.g., hiding direct publish button for `medium_manual`).
- **Accessibility**: `eslint-plugin-jsx-a11y` and keyboard navigation checks on tabs, modals, and editor controls.
- **E2E (`playwright`)**: Smoke test for Login -> Submit Idea -> Convert to Project -> View Brief -> Edit Variant -> Approve -> Trigger Mock Publish.

---

## 9. Acceptance Criteria

- [ ] All 10 navigation views exist and route cleanly without console errors.
- [ ] Editing LinkedIn, Portfolio, and External variants works independently with visible autosave and version history restore.
- [ ] Quality warnings and unverified claims are visibly surfaced before approval.
- [ ] Markdown previews render safely without XSS vulnerabilities.
- [ ] Build (`pnpm build`) produces a clean static bundle suitable for Cloudflare Pages.

---

## 10. Implementation Dependencies

- **Depends on**: `03-backend-implementation.md` (`/api/v1` OpenAPI contracts).
- **Blocks**: End-to-end verification in `10-testing-and-quality-assurance.md`.
