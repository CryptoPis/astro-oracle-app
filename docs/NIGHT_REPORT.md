# Night run report (branch `night-run`, from `room-v2`, tag `backup-before-night-run`)

Resume rule: read this file, continue from the first phase that is not DONE.
Baseline: 189 pytest tests passed (pytest installed into the venv; listed in requirements-dev.txt).

## Phases
- [ ] 1 Security and secrets review
- [ ] 2 Groq resilience
- [ ] 3 i18n and global readiness
- [ ] 4 Telegram Mini App readiness
- [ ] 5 Database, backup, Postgres confidence
- [ ] 6 Release readiness
- [ ] 7 Legal and privacy drafts
- [ ] 8 Quality sweep
- [ ] 9 Stars payments behind a flag

## Decisions
- pytest was missing in the venv: installed it (dev-only), added requirements-dev.txt.

## Open questions for the owner
(none yet)
