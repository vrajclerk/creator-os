# Architecture Diagrams

## 1. System context

```mermaid
flowchart LR
    Owner[Content Owner]
    App[CreatorOS]
    AI[AI Model Providers]
    Research[Research Sources]
    Storage[(PostgreSQL + Object Storage)]
    Social[Social/Publishing Platforms]
    CMS[Portfolio CMS]

    Owner <--> App
    App <--> AI
    App --> Research
    App <--> Storage
    App --> Social
    App --> CMS
```

## 2. Full logical architecture

```mermaid
flowchart TB
    U[User]
    FE[React + Vite Dashboard]

    subgraph API[FastAPI Modular Monolith]
      ROUTER[API Routers]
      IDEAS[Ideas Module]
      RESEARCH[Research Module]
      CONTENT[Content Project Module]
      ORCH[AI Orchestrator]
      LI[LinkedIn Engine]
      BLOG[Portfolio Blog Engine]
      EXT[External Article Engine]
      MEDIA[Media Module]
      PUB[Publishing Module]
      ANALYTICS[Analytics Module]
      PROFILE[Writing Profile Module]
    end

    subgraph WORKERS[Background Workers]
      JOBS[Durable Job Processor]
      SCHED[Scheduler / Cron]
    end

    subgraph DATA[Data Layer]
      PG[(PostgreSQL)]
      VEC[(pgvector)]
      R2[(Cloudflare R2)]
    end

    subgraph PROVIDERS[External Providers]
      LLM[Gemini / OpenAI-compatible / Ollama]
      WEB[Search / RSS / URL extraction]
      IMG[Image generation or templates]
      PAYLOAD[Payload CMS]
      BUFFER[Buffer]
      DEV[DEV.to]
      HASH[Hashnode]
      GITHUB[GitHub]
    end

    U --> FE --> ROUTER
    ROUTER --> IDEAS
    ROUTER --> CONTENT
    ROUTER --> PROFILE
    IDEAS --> PG
    CONTENT --> PG
    RESEARCH --> WEB
    RESEARCH --> PG
    RESEARCH --> ORCH
    ORCH --> LLM
    ORCH --> LI
    ORCH --> BLOG
    ORCH --> EXT
    LI --> MEDIA
    BLOG --> MEDIA
    EXT --> MEDIA
    MEDIA --> IMG
    MEDIA --> R2
    PROFILE --> PG
    CONTENT --> JOBS
    JOBS --> RESEARCH
    JOBS --> ORCH
    JOBS --> PUB
    SCHED --> JOBS
    PUB --> PAYLOAD
    PUB --> BUFFER
    PUB --> DEV
    PUB --> HASH
    PUB --> GITHUB
    PUB --> PG
    ANALYTICS --> BUFFER
    ANALYTICS --> PG
    PG <--> VEC
```

## 3. Content generation sequence

```mermaid
sequenceDiagram
    actor User
    participant UI as React UI
    participant API as FastAPI
    participant DB as PostgreSQL
    participant Worker as Worker
    participant Research as Research Adapter
    participant LLM as AI Provider

    User->>UI: Submit idea / URL / notes
    UI->>API: POST /content/projects
    API->>DB: Create project and idea
    API-->>UI: project_id
    UI->>API: POST /projects/{id}/research
    API->>DB: Create research job
    API-->>UI: job_id
    Worker->>Research: Collect sources
    Research-->>Worker: Sources and extracted claims
    Worker->>DB: Save research results
    Worker->>LLM: Generate master brief
    LLM-->>Worker: Structured master brief
    Worker->>DB: Save brief
    Worker-->>UI: Job status available
    User->>UI: Request content variants
    UI->>API: POST /projects/{id}/generate
    API->>DB: Create generation jobs
    Worker->>LLM: Generate platform-specific variants
    LLM-->>Worker: Structured outputs
    Worker->>DB: Save variants and versions
    UI->>API: GET project and variants
    API-->>UI: Editable content package
```

## 4. Approval and publishing sequence

```mermaid
sequenceDiagram
    actor User
    participant UI
    participant API
    participant DB
    participant Worker
    participant Adapter as Publishing Adapter
    participant Platform

    User->>UI: Approve a content variant
    UI->>API: POST /variants/{id}/approve
    API->>DB: Verify review state and record approval
    User->>UI: Publish or schedule
    UI->>API: POST /publish-jobs
    API->>DB: Create idempotent publish job
    Worker->>DB: Claim job
    Worker->>Adapter: Publish approved payload
    Adapter->>Platform: API request
    Platform-->>Adapter: External post/document ID
    Adapter-->>Worker: Publication result
    Worker->>DB: Save publication record and job status
    UI->>API: GET publication status
    API-->>UI: Published URL/status
```

## 5. Content state machine

```mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Generating
    Generating --> Review
    Generating --> Failed
    Failed --> Generating
    Review --> Editing
    Editing --> Review
    Review --> Approved
    Approved --> Scheduled
    Approved --> Publishing
    Scheduled --> Publishing
    Publishing --> Published
    Publishing --> PublishFailed
    PublishFailed --> Scheduled
    Published --> Archived
```

Rules:
- A variant cannot be published unless approved.
- Editing an approved version creates a new version and returns the variant to review.
- Publishing retries must use the same idempotency identity where appropriate.
- A published version is immutable; corrections create a new version/update operation.
