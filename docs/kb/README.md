# ITSM knowledge base

Markdown articles ingested by the RAG assistant. `POST /ingest` indexes every `*.md` file in this directory except this `README.md`. Document ids are the file stems (`password-reset`, `vpn-access`, and so on); citations on `POST /ask` refer to those ids.

| File | Topic |
|------|--------|
| `password-reset.md` | Self-service and help-desk password reset |
| `vpn-access.md` | Remote VPN access and client setup |
| `incident-management.md` | Priority model, logging, escalation |
| `service-request.md` | Catalog requests |
| `email-outlook.md` | Mailbox, quarantine, phishing reports |
| `laptop-support.md` | Standard build and hardware failures |
| `access-management.md` | Joiner-mover-leaver and access reviews |
| `change-management.md` | Standard, normal, and emergency change |
| `mfa-and-security.md` | MFA enrollment and lost factors |
| `printer-and-office.md` | Follow-me printing and office devices |
| `sla-and-metrics.md` | First response, resolution, CSAT |
| `knowledge-article-tips.md` | Article structure, ownership, linking |

Identity and security URLs in the articles use the `example.com` domain. Replace them with the live portals of the environment before indexing a deployment corpus.

Point `ITSM_RAG_DOCS_DIR` at another directory of markdown files to load a different knowledge base.
