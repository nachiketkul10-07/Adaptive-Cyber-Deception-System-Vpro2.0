# ADCS architecture figures

These eight Mermaid source files map to the roadmap's requested Figures 1–8. They describe the current repository behavior and explicitly label prototype boundaries; they do not reproduce aspirational patent or roadmap behavior as if it were implemented.

| Figure | File | Scope |
|---|---|---|
| 1 | `fig-01-overall-architecture.mmd` | Current application architecture and storage/security boundaries |
| 2 | `fig-02-request-workflow.mmd` | Request-level authorization, scoring, response, persistence, and cleanup |
| 3 | `fig-03-behavioral-risk-engine.mmd` | Implemented features, model baseline, weighted score, and limitations |
| 4 | `fig-04-decision-policy.mmd` | Current response-policy precedence and bounded random branch |
| 5 | `fig-05-content-generation.mmd` | File transformation, trace, temporary artifact, and format limits |
| 6 | `fig-06-trust-continuous-verification.mmd` | Per-request scoring, trust updates, refresh cadence, and feedback |
| 7 | `fig-07-deployment-boundary.mmd` | Local deployment, optional Compose profile, and mediation boundary |
| 8 | `fig-08-component-sequence.mmd` | Cross-component interaction sequence |

Figure sources are text, versionable Mermaid files. PDF and roadmap DOCX images remain source illustrations; the roadmap DOCX package has undeclared media content types. The DOCX text was extracted directly and its seven images were inspected, but page-layout rendering was unavailable because LibreOffice is not installed here.
