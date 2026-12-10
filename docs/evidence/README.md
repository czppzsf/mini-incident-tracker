# Test evidence

The report and the machine-readable summary identify the environment and outcome of each check. Hostnames in Docker command output are replaced with anonymous aliases. Browser screenshots contain a synthetic record or the application heading.

For a new deployment, follow the evidence procedure in the project README. Keep public access results associated with the actual host and URL tested.

## Recorded verification

All five checks passed on 2026-12-10 on the demo host: a Windows 11 laptop running Docker Desktop with the WSL 2 engine as the single Swarm manager and worker. The images were published to Docker Hub as czppzsf/incident-api:1.0.0 and czppzsf/incident-frontend:1.0.0. The web UI and incidents API returned HTTP 200 through the Cloudflare Quick Tunnel https://bar-lived-mattress-gear.trycloudflare.com, which is also the submitted demo URL.

An earlier independent run on an Ubuntu GitHub-hosted runner with Docker Engine 28.0.4 and a loopback image registry also passed all five checks.

[GitHub Actions verification run](https://github.com/czppzsf/mini-incident-tracker/actions/runs/48608806296)
