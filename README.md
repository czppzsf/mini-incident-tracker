# Mini Incident Tracker

A small incident queue for recording fictional operational incidents. Create a record with a title, description and severity, view its creation time, and change its status through **New**, **In Progress** and **Resolved**. The browser displays the stored UTC timestamp in its local time zone.

## Architecture

```mermaid
flowchart TD
  browser["Browser"]
  public["Cloudflare Quick Tunnel"]
  web["Nginx frontend · 1 replica"]
  api["Python REST API · 2 replicas"]
  db["PostgreSQL · 1 replica"]
  volume["Local named volume"]
  secret["Docker secret"]
  browser -->|"Public HTTPS"| public
  public -->|"HTTP to host :8080"| web
  browser -->|"Local HTTP :8080"| web
  web -->|"web overlay · api:8000 (VIP)"| api
  api -->|"data overlay · db:5432"| db
  db --> volume
  secret --> api
  secret --> db
```

Nginx serves the static browser UI and proxies same-origin `/api/` requests. The Python service validates inputs and executes parameterized SQL with psycopg. Each request uses a database transaction and can be served by either API replica. PostgreSQL generates the record ID and creation timestamp and enforces field constraints. Swarm manages the replica count and health-based replacement. The API health check verifies a database query against the incidents table.

The manager runs all three services in the single-node demo. Only frontend port `8080` is published. The frontend and API share the `web` overlay. The API and database share the internal `data` overlay. The deploy script creates a random Docker secret and labels one node to keep the database with its local volume. The browser has no direct route to PostgreSQL.

## Prerequisites

- A powered-on Linux machine or VM with Docker Engine, or Docker Desktop with the WSL 2 Linux backend on Windows. The host must stay online during the demo.
- Docker CLI and engine, Git, Bash, OpenSSL, and outbound registry access. On Windows, Git for Windows provides Bash and OpenSSL.
- A Docker Hub namespace or GHCR namespace with push access for both custom images. Sign in with the registry's own browser/terminal flow. Keep credentials outside Git. Private image access is forwarded to Swarm with `--with-registry-auth`.
- `cloudflared` for the public demo, plus Python 3.12 and Chromium for the automated evidence capture.

### Windows setup

1. Extract the project and open an **Administrator PowerShell** in the project folder. Use an approved machine. To allow the downloaded scripts in this one session and install any missing tools, run:

   ```powershell
   Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
   .\scripts\Setup-Windows.ps1 -Install
   ```

   Restart Windows if prompted, open a fresh PowerShell and rerun the same commands. Run the setup script without `-Install` to check availability. Docker Desktop supplies its own WSL distribution. Use `wsl --install -d Ubuntu` or the script's `-Ubuntu` option only if you also need a separate Ubuntu distribution.

2. Open **Docker Desktop** from Start. Complete its first-run screen. In **Settings → General**, select **Use the WSL 2 based engine**, apply changes if requested, and wait for **Engine running**. In a new PowerShell, confirm that `docker info --format '{{.OSType}}'` prints `linux`.

3. For Docker Hub, run `docker login` and finish the browser device flow. Deploy with your lowercase Docker Hub account or organization namespace.

   ```powershell
   .\scripts\Deploy-Windows.ps1 -RegistryNamespace 'docker.io/YOUR-LOWERCASE-NAMESPACE'
   ```

### Linux or VM setup

On a Linux host with Docker Engine installed, sign in with `docker login` for Docker Hub, then run:

```bash
export REGISTRY_NAMESPACE=docker.io/YOUR-LOWERCASE-NAMESPACE
export IMAGE_TAG=1.0.0
bash scripts/deploy.sh
```

Use a new `IMAGE_TAG` (`-Tag` on Windows) for a changed release. For GHCR use `ghcr.io/your-lowercase-account` and sign in to GHCR before building. With more than one eligible interface, pass `--advertise-addr <node-IP>` to the Bash script or `-AdvertiseAddr <node-IP>` to PowerShell. Use a single test manager for the evidence script, which stops a container on that manager. The script reuses the existing Swarm and Docker secret. When rebuilding is unnecessary, `SKIP_PUBLISH=1` or `-SkipPublish` deploys the existing published tags.

The script initializes Swarm if required, creates the secret once, builds both Dockerfiles and pushes the image tags. It runs `docker stack deploy --with-registry-auth -c stack.yml incident-tracker` from the project root. `docker stack deploy` reads the published image references and the SQL config file.

```text
docker node ls
docker stack services incident-tracker
docker stack ps incident-tracker
```

Wait for `frontend 1/1`, `api 2/2` and `db 1/1`. Open **http://localhost:8080** on the host.

## Public demo access

**Current public application URL:** Pending verification on a demo host.

With the stack running, use a second terminal and start the tunnel:

```text
cloudflared tunnel --url http://localhost:8080
```

On Windows, `.\scripts\Start-Tunnel.ps1` checks the web origin and runs the same command. Copy the HTTPS address printed by Cloudflare. Keep Docker, the host and the tunnel process running throughout the demo. When a restart assigns a fresh URL, re-run external verification, regenerate the PDF, and update this section and the submission links. Confirm the URL in a browser on mobile data with Wi-Fi off when possible. Stop public exposure with **Ctrl+C** in the tunnel terminal after the demo.

### Optional browser-based demo host

If an approved Windows or Linux host is unavailable, the repository contains a GitHub Codespaces configuration for a one-node Swarm. This route requires available free personal Codespaces quota and permission to forward a public port. Launch it shortly before the demo so the environment stays active. Check Docker and Swarm compatibility on the actual Codespace before depending on it.

1. In GitHub, open this repository, select **Code → Codespaces → Create codespace on main**, and wait for the browser editor and its terminal.
2. Run `docker info` and then `bash scripts/deploy-local-registry.sh`. The latter publishes both application images to a loopback registry accessible by the Swarm node. The registry port is available only inside the demo environment. Check `docker stack services incident-tracker`.
3. In the **Ports** tab, forward port **8080** if needed, select **Port Visibility → Public** and copy its forwarded HTTPS address. Do this for port 8080 only. Run the evidence suite and open the URL from a browser using a second network. If public forwarding or Swarm is unavailable, use an approved host and the Quick Tunnel procedure.
4. After the demo, remove public visibility and stop the Codespace. A stopped Codespace cannot serve the public link.

- [GitHub — Forwarding ports in your Codespace](https://docs.github.com/en/codespaces/developing-in-a-codespace/forwarding-ports-in-your-codespace)
- [GitHub — Codespaces billing and included usage](https://docs.github.com/en/billing/concepts/product-billing/github-codespaces)

## Testing and evidence

Run all five tests against the stack. The script restores the API replica count to two at the end and leaves the synthetic incident in the database. Test 4 restarts the single database container and briefly interrupts storage access. Use a dedicated demo stack.

```powershell
.\scripts\Test-Windows.ps1 -PublicUrl 'https://YOUR-ACTUAL-TUNNEL.trycloudflare.com'
```

Linux equivalent:

```bash
python3 -m venv test-runs/venv
source test-runs/venv/bin/activate
pip install -r tests/requirements.txt
python -m playwright install --with-deps chromium
python tests/verify.py --public-url 'https://YOUR-ACTUAL-TUNNEL.trycloudflare.com'
python docs/make_report.py --evidence test-runs/latest --output test-runs/Mini_Incident_Tracker_Report.pdf
```

The runner records node/service/task output, form creation/read-back/status changes in Chromium, scaling, replacement task IDs, database container/volume evidence, and public HTTPS checks. It replaces node hostnames with aliases. Browser screenshots are restricted to the synthetic incident or app heading. See [Evidence](docs/evidence/) for any captured project results. The GitHub Actions workflow can independently run tests 1–4 with a disposable Linux Swarm and loopback registry and upload an evidence artifact. Manually dispatch the workflow with `verify_public` enabled to test an HTTPS tunnel during the job. The runner closes that tunnel at the end. Use the resulting artifact as test evidence and the demo host URL for the submission.

| Test | Acceptance criterion |
| --- | --- |
| 1. Functional | Create through the browser, display the saved title/severity/time, update status through all three values, verify after reload |
| 2. Scaling | API starts at `2/2`, then reaches `3/3` with three running tasks |
| 3. Task recovery | Stop one API container and observe a new Swarm task ID in the same slot |
| 4. Persistence | Force database task replacement, verify new container ID and the same volume and node, then compare the saved record |
| 5. External access | Chromium loads the HTTPS UI and reads the incidents API, ideally from a second network |

## API and implementation

| Route | Behavior |
| --- | --- |
| `GET /api/incidents` | Return incidents newest first |
| `POST /api/incidents` | Accept `title`, `description`, `severity`; return the saved record with HTTP 201 |
| `PATCH /api/incidents/{id}` | Accept `status` and return the updated record |
| `GET /health` | Verify database access on the API container's internal port |

See [Live demo](docs/DEMO.md) for the speaking script and [Assessment mapping](docs/ASSESSMENT.md) for the six grading categories.

## Known limitations

- One manager hosts every service. Task replacement is demonstrable. Host loss takes the app and its local volume offline.
- The demo has no user accounts. Anyone with the public URL can view or update the fictional records. Enter synthetic data only. Close the tunnel when the demo ends.
- The database schema initializes on first boot of an empty volume. Future schema changes require a migration. Back up the volume before making changes.
- PostgreSQL uses its initialization role for the demo API. A production deployment should separate provisioning privileges from the API role and add authentication and backups.
- Quick Tunnel addresses are temporary. Keep the host awake and the tunnel terminal open.

## References

The assignment brief defines deliverables and acceptance checks. Course materials 02 (Docker), 03 (Docker Compose) and 04 (Docker Swarm) supply the image, YAML, service, network and orchestration concepts. Course 01 introduces virtualization and containerization. Courses 05 (NoSQL) and 06 (Kubernetes) provide storage and orchestration context.

- [Docker — Deploy a stack to a swarm](https://docs.docker.com/engine/swarm/stack-deploy/)
- [Docker — Desktop on Windows](https://docs.docker.com/desktop/setup/install/windows-install/)
- [Docker — WSL 2 backend on Windows](https://docs.docker.com/desktop/features/wsl/)
- [Microsoft Learn — WSL command reference](https://learn.microsoft.com/en-us/windows/wsl/basic-commands)
- [Cloudflare — Quick Tunnels](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/)
