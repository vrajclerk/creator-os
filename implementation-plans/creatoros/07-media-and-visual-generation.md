# 07 - Media & Visual Generation Plan

## 1. Objective

Implement object storage (Cloudflare R2 + local S3-compatible dev adapter), secure image upload validation, aspect-ratio-safe derived previews, template-based SVG/HTML technical diagrams, AI image prompt generation, and LinkedIn carousel slide editing + PDF export (`creatoros-implementation-docs/infrastructure/deployment-and-operations.md` §4 & `planning/implementation-roadmap.md` Phase 3).

---

## 2. Existing Implementation Analysis

- No object storage client, upload endpoints, image processing, or carousel builder exists in `D:\AI Content Generator`.
- Key requirements from docs:
  - Store original uploads and derived variants under separate immutable/versioned object keys in Cloudflare R2 (never store binary image data in PostgreSQL).
  - Validate MIME type, extension, magic bytes, and file size; persist `width`, `height`, `file_size_bytes`, `checksum_sha256`, and `alt_text`.
  - Support LinkedIn carousels (5-8 slides, slide reordering, individual slide copy editing, slide image generation, and PDF export for LinkedIn document posts).
  - Minimize recurring costs: prefer deterministic HTML/SVG template rendering for clean developer carousels/diagrams before optional paid image generation APIs.

---

## 3. Required Changes

Create `backend/app/integrations/storage/` (`ObjectStorageProvider`, `S3StorageProvider`, `LocalStorageProvider`) and `backend/app/modules/media/` (upload presigning/verification, Pillow image inspection/resizing, SVG/HTML carousel & diagram renderer, PDF exporter, and `variant_media_assets` attachment API).

---

## 4. Proposed Implementation

### 4.1 Object Storage Abstraction & Key Layout

```python
class ObjectStorageProvider(Protocol):
    async def create_presigned_upload(self, key: str, mime_type: str, max_bytes: int, expires_in: int = 900) -> PresignedUpload: ...
    async def create_presigned_download(self, key: str, expires_in: int = 3600) -> str: ...
    async def put_bytes(self, key: str, data: bytes, mime_type: str) -> None: ...
    async def get_bytes(self, key: str) -> bytes: ...
    async def delete_object(self, key: str) -> None: ...
```

- **Implementations**:
  - `S3StorageProvider` (`boto3` configured for Cloudflare R2 endpoint `https://<R2_ACCOUNT_ID>.r2.cloudflarestorage.com` or local MinIO).
  - `LocalDiskStorageProvider` (for zero-Docker local dev & pytest, serving signed local dev routes).
- **Immutable Object Key Convention**:
  - `projects/{project_id}/originals/{asset_id}.{ext}`
  - `projects/{project_id}/derived/{parent_asset_id}/{variant_name}_{asset_id}.{ext}`
  - `projects/{project_id}/carousels/{variant_id}/slide_{n}_{asset_id}.png`
  - `projects/{project_id}/exports/{variant_id}/carousel_{asset_id}.pdf`

### 4.2 Upload Flow & Validation

1. Client calls `POST /api/v1/media/upload-url` with `{project_id, filename, mime_type, file_size_bytes}`.
   - Allowlist MIME types: `image/png`, `image/jpeg`, `image/webp`, `image/svg+xml`, `application/pdf`.
   - Enforce size limit (e.g., 10 MB images, 25 MB PDFs).
   - Server generates `asset_id` + immutable `storage_key` and returns presigned PUT URL.
2. Client uploads directly to R2/MinIO.
3. Client calls `POST /api/v1/media/complete-upload` with `{asset_id, project_id, storage_key, alt_text}`.
   - Backend downloads/reads header bytes (or full object up to cap), verifies **actual file magic bytes** match declared MIME type (and rejects active `<script>` / `onload=` payloads inside uploaded SVGs!), computes `checksum_sha256` and exact `width`/`height` via Pillow, and commits `media_assets`.
   - On validation failure, deletes the uploaded object and returns `422`.

### 4.3 Carousel & Template Graphics Pipeline

- **Data Model**:
  - Carousel slide text/structure lives in `content_variants.metadata["slides"]` (ordered array of `{slide_id, index, role, heading, body, code_snippet, theme}`), keeping slide text versioned inside `content_versions`!
  - Rendered slide PNGs and the compiled PDF are stored in `media_assets` (`carousel_slide` / `exported_pdf`) and linked via `variant_media_assets`.
- **Rendering Strategy (Locked Recommended Choice)**:
  - Build deterministic, clean developer-branded HTML/CSS/SVG slide templates (1080x1350 4:5 portrait LinkedIn carousel ratio and 1200x628 / 16:9 blog featured image ratio).
  - Render slides to PNG and multi-page PDF using **Playwright headless Chromium** inside the worker container (`PlaywrightSlideRenderer` behind a `SlideRenderer` protocol), ensuring pixel-identical PNG slides and PDF pages from a single HTML/CSS template, with Pillow used for image inspection/resizing and `MockSlideRenderer` in fast unit tests.
- **AI Image Prompts & Optional Image Generation**:
  - `PortfolioEngine` and `LinkedInEngine` always generate a structured `image_prompt_brief` (usable manually or via an optional `ImageGenerationProvider` interface such as Gemini Imagen when enabled).

---

## 5. Files/Modules Expected to Be Created or Modified

- `backend/app/integrations/storage/{base.py,s3_r2.py,local.py}`
- `backend/app/modules/media/{service.py,validator.py,processor.py,carousel_renderer.py,templates/*.html,schemas.py,router.py}`
- `frontend/src/components/media/` & `frontend/src/features/media-library/` & Carousel Editor inside `frontend/src/features/content-studio/`.

---

## 6. API and Database Dependencies

- Depends on `media_assets`, `variant_media_assets`, `content_projects`, `content_variants`, and `jobs` (`02-database-implementation.md`).
- Exposes media upload, attachment, generation, and carousel PDF export endpoints (`03-backend-implementation.md`).

---

## 7. Security Considerations

- **Magic-Byte Verification**: Never trust client-supplied `Content-Type` or file extension; inspect file header bytes server-side after upload.
- **SVG XSS Prevention**: Either disallow raw SVG uploads or strip `<script>`, `<foreignObject>`, and `on*` event attributes using a strict XML allowlist sanitizer before storage/serving.
- **Private Bucket by Default**: Configure R2 bucket without public directory listing; serve previews via presigned URLs or a dedicated public CDN path only for non-sensitive published assets.

---

## 8. Testing Requirements

- **Upload Validation Tests**: Reject spoofed `.png` containing HTML/script bytes, oversized payloads, and unsafe SVGs.
- **Presigned Flow & Metadata Tests**: Verify `width`, `height`, `checksum_sha256`, and `parent_asset_id` persistence using `LocalDiskStorageProvider` / mocked S3.
- **Carousel Export Tests**: Verify 6-slide reorder + render produces 6 ordered PNG assets + 1 valid multi-page PDF without overwriting original uploads.

---

## 9. Acceptance Criteria

- [ ] Original uploads are stored immutably in R2/S3 and never overwritten by derived variants.
- [ ] Spoofed MIME types and oversized uploads are rejected before DB commit.
- [ ] Carousel slides can be edited, reordered, regenerated individually, previewed at exact aspect ratios, and exported as a multi-page PDF.
- [ ] One media asset can be attached to multiple variants via `variant_media_assets`.

---

## 10. Implementation Dependencies

- **Depends on**: `02-database-implementation.md`, `03-backend-implementation.md`, `04-frontend-implementation.md`.
- **Blocks**: Visual attachments & carousel PDF publishing in `08-publishing-integrations.md`.
