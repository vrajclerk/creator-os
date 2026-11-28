# IDE Handoff Prompt

You are implementing CreatorOS using the documentation in this folder.

Before coding:
1. Read `README.md` and all documents in the prescribed order.
2. Inspect the existing repository, package versions, conventions, tests, and deployment setup.
3. Identify existing reusable components and integrations. Do not assume the repository is empty.
4. Produce a repository assessment and a phased implementation plan mapped to the documents.
5. Identify contradictions or missing decisions and ask only blocking questions. Do not invent external API capabilities.

Implementation rules:
- Start with Phase 0 and Phase 1 only.
- Use modular monolith architecture.
- Keep domain logic in FastAPI.
- Use migrations.
- Write tests with each feature.
- Use Markdown as canonical content.
- Keep AI and publishing providers behind interfaces.
- Require explicit human approval before public publishing.
- Do not implement browser automation for ChatGPT.
- Do not implement every platform in the first milestone.
- Keep secrets out of source control and frontend bundles.
- Update documentation when a design decision changes.

At the end of each phase, report:
- files changed
- architecture decisions
- migrations
- API endpoints
- tests run and results
- known limitations
- next phase dependencies
