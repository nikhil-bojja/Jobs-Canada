# Career Radar quality policy

Every scheduled three-hour collection and every main-branch push affecting jobs, collector, UI or tests runs input validation, Python unit and offline adapter contracts, collection, generated-data reconciliation, JavaScript syntax checks, dashboard integration checks, real Chromium desktop/mobile tests and exact-file deployment verification. Pull requests use a read-only workflow against fixtures and the checked-in snapshot; they do not publish.

Failure policy: stop before publishing if any pre-deployment gate fails. The last deployed site remains available. If a post-deployment hash check fails, investigate the actual deployed artifact and repair or restore the last known good version; do not report success from an older deployment. Never bypass tests or restrictions to inflate coverage. Source errors are tracked as data, not automatically fatal unless collection evidence collapses. No test suite can guarantee zero defects.

Local commands:
```sh
python -m collector.quality_gate input
python -m unittest discover -s tests -v
python -m collector.quality_gate output
node tests/test_company.js
node tests/test_dashboard.js
python -m pip install -r tests/requirements.txt
python -m playwright install chromium
python tests/browser_check.py
```

When a scheduled agent sees a failed run, inspect the actual failed job logs, reproduce with a focused regression test, propose the smallest safe fix, run the full suite, and verify the new deployment. Preserve historical vacancies, provider restrictions and application status.
