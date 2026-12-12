# Website project coordination

- The current Codex repo remains the Telegram Bot + Admin-only + shared backend project.
- The user says a separate ChatGPT project is building the customer website under MASTER PROMPT WEB V5.0, with 72 tasks; expected delivery is `LHB-Web-V5.0-Fullstack-Codex-Handoff.zip`.
- The later integration should use the latest `main` API contracts, schema, auth docs, and test reports from this repository.
- Target website branch: `website-ban-al-va-premium`.
- This session/new context must **not** checkout or modify that branch, import the whole customer storefront into `main`, deploy Vercel, or create a second backend.
- Only integrate approved Admin-only material in this project. The approved V2.4.2 Command Center remains partially integrated; see [Task 11](../../reports/V11_TASK11_ADMIN_INTEGRATION.md).

Integration handoff references: [Admin API](../ADMIN_API_CONTRACT.md), [Hybrid API](../HYBRID_API_CONTRACT.md), [Website integration handoff](../WEBSITE_INTEGRATION_HANDOFF.md), and [Task 11 report](../../reports/V11_TASK11_ADMIN_INTEGRATION.md).
