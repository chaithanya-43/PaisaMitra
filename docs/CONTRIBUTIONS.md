# Checkpoint 04 — shared repository integration
This is a complete runnable snapshot for the planned Dec 27 milestone. First compare against the actual current develop branch; the starting snapshot was the previously delivered CP02.1 package, not a fresh remote checkout. Preserve independently written changes. Do not replace your existing .git, .env, data, node_modules or venv. Review/test generated code before making actual contributions. Do not claim that either teammate independently authored generated baseline code.

## Chaithanya (backend owner, feature/core-ledger)
Review and integrate backend/app/ledger_store.py, backend/app/main.py, backend/tests/test_ledger.py and shared config. Also inspect backend/app/insights.py and backend/tests/test_insights.py.

## Shalini (product owner, feature/voice-experience)
Review and integrate frontend/src/main.jsx, frontend/src/Capture.jsx, frontend/src/api.js, frontend/src/style.css, and associated tests. Also frontend/src/Insights.jsx.

## Workflow
Each member updates their own branch from develop, merges ONLY the owned/reviewed paths (manual copy or patch against current branch), tests, reviews git diff and staged paths, then creates a PR. Do not push duplicate whole-project commits or force push. A designated maintainer owns shared README/docs/gitignore/.dockerignore updates. The backend and frontend branches are integrated into develop only after cross-module checks, then released through a reviewed main PR. CP04 is cumulative; after CP03 is merged, compare the CP04 files rather than overwriting. Keep private keys out of history. 

## Scoring revision ownership
Chaithanya: backend contract/provider, negative tests, CI, privacy and hosted smoke checks. Shalini: language review, capture UX, sample workspace, real voice/mobile tests and demo video. Review overlapping files together. Both make genuine reviewed changes, not duplicate commits.
