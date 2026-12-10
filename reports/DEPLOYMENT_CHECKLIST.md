# Deployment Checklist — V10

## Completed locally

- [x] Existing `main` source and `origin/main` SHA checked before edits.
- [x] Brand constants, source logo, Admin logo route, support default and Telegram display strings updated.
- [x] Bot Docker module closure updated for `brand.py`.
- [x] Focused branding and packaging tests pass.
- [x] Final regression 406/406 in 261.413 s; compileall, Compose config and diff check pass.
- [x] Local isolated SQLite mock benchmark at 10/50/100 concurrent writes; see [performance results](PERFORMANCE_TEST_RESULTS.md).
- [x] Source checkpoint `16495b05e2359e2bcd9f879e6403d0ae3ea5baca` pushed and fetch-verified on `origin/main`.

## Blocked / not run

- [ ] Supabase organization/project and schema: no organization currently present; no project created.
- [ ] Cloudflare compatible webhook/backend/queue: no resource created; current app is not Worker-compatible as-is.
- [ ] Vercel: no project; Hobby is non-commercial.
- [ ] BotFather bot creation/getMe: no bot credential or owner-ID proof used.
- [ ] Supplier authenticated read: key exposed; rotate first.
- [ ] Actual staging smoke, webhook, cron, queue, DB migration, backup/restore: not run.
- [ ] Production sales/payment: explicitly locked pending owner approval.

No cloud terms were accepted and no paid resource or billing method was added.
