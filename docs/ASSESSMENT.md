# Assignment assessment mapping

| Category | Max | Implementation and evidence |
| --- | ---: | --- |
| Working application and three services | 20 | `frontend/`, `api/app.py`, `database/10-incidents.sql`, `stack.yml`. Runtime: `swarm.txt` and `01-functional.*`. |
| Dockerfiles, images and reproducible deployment | 25 | `api/Dockerfile`, `frontend/Dockerfile`, `scripts/deploy.sh`, `scripts/Deploy-Windows.ps1`. Runtime: deployment and image references in `swarm.txt`. |
| Networking, persistence and security | 15 | `stack.yml`, `frontend/default.conf`, `scripts/deploy.sh`. Runtime: published port in `swarm.txt`, kept volume in `04-persistence.txt`. |
| Scaling, recovery and tests | 15 | `tests/verify.py`, `02-scaling.txt`, `03-recovery.txt`, `04-persistence.txt`, and `summary.json`. |
| Public internet access | 10 | `scripts/Start-Tunnel.ps1` and README instructions. `05-external.*` records HTTP 200 from the UI and API on the public test tunnel. Use an active demo host and its current URL for submission. |
| Documentation and demonstration | 15 | `README.md`, `docs/DEMO.md`, the [English PDF](Mini_Incident_Tracker_Report.pdf) and [submission links](SUBMISSION_LINKS.md). A reachable Git repository and public app URL must be included in the submission. |

Evidence filenames refer to the specific run under `docs/evidence/` or the output directory passed to the test runner. Use the actual results in `summary.json` or the report to distinguish completed checks from pending items.
