# Test evidence

The report and the machine-readable summary identify the environment and outcome of each check. Hostnames in Docker command output are replaced with anonymous aliases. Browser screenshots contain a synthetic record or the application heading.

For a new deployment, follow the evidence procedure in the project README. Keep public access results associated with the actual host and URL tested.

## Recorded verification

All five checks passed on an Ubuntu GitHub-hosted runner with Docker Engine 28.0.4. The runner was the single Swarm manager and worker and used a loopback image registry. The web UI and incidents API returned HTTP 200 through Cloudflare Quick Tunnel. The workflow closed that tunnel after the external test, so the recorded HTTPS address is historical evidence.

[GitHub Actions verification run](https://github.com/czppzsf/mini-incident-tracker/actions/runs/48608806296)
