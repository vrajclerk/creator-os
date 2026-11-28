# Frontend Design

## 1. Product experience

The UI is a personal editorial workspace, not a complex social media management suite.

Primary navigation:
- Dashboard
- Idea Inbox
- Research
- Content Studio
- Content Library
- Publishing Calendar
- Media Library
- Analytics
- Writing Profile
- Integrations/Settings

## 2. Dashboard

Show:
- ideas in inbox
- drafts awaiting review
- approved content
- scheduled content
- recently published content
- recent generation failures
- quick create input

Avoid vanity metrics dominating the dashboard.

## 3. Content creation flow

Input options:
- raw idea
- URL
- notes
- trend selected from discovery
- existing article to repurpose

After submission, show a project workspace with progress for:
- research
- master brief
- LinkedIn
- portfolio
- external articles
- media
- approval
- publishing

## 4. Content Studio

Three primary tabs:
1. LinkedIn
2. Portfolio
3. External

Each tab has:
- editable title/body
- live preview
- section-level regenerate action
- version history
- source/claim panel
- quality warnings
- save status
- approval controls

Regenerating a LinkedIn hook must not regenerate the portfolio article.

## 5. Editor strategy

Use Markdown as canonical content. A Markdown-capable editor is suitable for the first release. A rich editor may be introduced later, but it must preserve Markdown or a lossless equivalent.

For LinkedIn carousel:
- slide list/navigation
- slide preview
- edit slide text
- reorder slides
- regenerate selected slide
- export PDF
- retain individual slide images

For portfolio:
- Markdown editor
- SEO metadata panel
- internal-link suggestions
- featured image panel
- CMS preview status

For external:
- platform selector
- platform-specific title/tags
- canonical URL control
- capability status (draft/publish/schedule supported or not)

## 6. Approval UX

Show warnings before approval:
- unresolved factual claims
- missing sources
- personal experience not provided
- duplicate-content warning
- platform capability warning
- missing metadata

Approval applies to an exact content version. Editing after approval invalidates approval.

## 7. Responsive and accessibility requirements

- Desktop-first editing workflow, still responsive on mobile.
- Keyboard-accessible controls.
- Clear focus states.
- Proper labels and error messages.
- Avoid tiny text in previews.
- Preserve original media aspect ratio.
- Show image crop preview for destination-specific variants.
- Autosave with visible save state and conflict handling.

## 8. Suggested frontend structure

```text
src/
  app/
  components/
    editor/
    preview/
    media/
    layout/
    feedback/
  features/
    dashboard/
    ideas/
    research/
    content-studio/
    content-library/
    calendar/
    analytics/
    writing-profile/
    integrations/
  services/
  hooks/
  schemas/
  types/
  utils/
```

Use TanStack Query for API/server state. Keep local transient UI state local or in Zustand only where shared across screens.
