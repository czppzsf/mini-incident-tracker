# Live demo · Mini Incident Tracker

## Before presenting

Start Docker, verify the three services and start the tunnel on the manager host. Keep the host awake and the tunnel terminal open. Open the public HTTPS address on mobile data if available. Keep the local URL and the captured evidence ready. Open a terminal in the project directory and the five files listed below. Run the evidence suite on the dedicated deployment before presenting.

## Six-minute walkthrough

| Time | Show | Say |
| --- | --- | --- |
| 0:00 | Public browser tab | “Mini Incident Tracker is a three-service Docker Swarm stack. This HTTPS address reaches the Nginx entry point through a Cloudflare Quick Tunnel.” |
| 0:35 | New incident form | “I will log a fictional alert. The API validates the input, inserts one PostgreSQL row and returns HTTP 201. The list shows the severity and creation time.” |
| 1:15 | Change status twice and reload | “I can move this incident from New to In Progress and then Resolved. A reload reads the updated row through the API.” |
| 1:50 | Node, services and tasks | “This node is the manager and executes all tasks. There are three service types and four running application containers. The two API tasks are replicas of one service.” |
| 2:30 | Scale API and stop one task | “The desired replica count is now three. I will stop one API container and wait for Swarm to start a new task in the same slot.” |
| 3:45 | Source and persistence evidence | “Both API replicas read and write the same PostgreSQL service. The named volume stays on this labeled node as the database task is replaced.” |
| 5:05 | Explain scope and restore baseline | “This demo proves task-level recovery. Host loss takes all three services offline. The public link lasts as long as the demo host and tunnel stay up.” |

Use this synthetic incident if useful. Title **Telemetry alerts delayed**, description **Synthetic monitoring events reached the demo dashboard late**, severity **High**.

## Manager commands · PowerShell

```powershell
docker node ls
docker stack services incident-tracker
docker stack ps incident-tracker
docker service scale incident-tracker_api=3
docker service ps --filter desired-state=running incident-tracker_api

$oldTask = docker service ps --no-trunc --filter desired-state=running --format '{{.ID}}' incident-tracker_api | Select-Object -First 1
$container = docker inspect --type task --format '{{.Status.ContainerStatus.ContainerID}}' $oldTask
docker stop $container
$oldTask
docker service ps --no-trunc incident-tracker_api
docker stack services incident-tracker

docker service scale incident-tracker_api=2
```

Wait until three tasks show **Running** before stopping a container. After the stop, rerun `docker service ps --no-trunc incident-tracker_api` until the replacement in the same replica slot shows **Running**. Point to both task IDs. Verify `3/3` before restoring `2/2`. On Linux, obtain the first task with `docker service ps --no-trunc --filter desired-state=running --format '{{.ID}}' incident-tracker_api | head -n 1`.

Use the persistence evidence in the report to keep the live demo moving. To demonstrate it live, record the old container ID and the volume from `docker inspect`, run `docker service update --force incident-tracker_db`, wait for the API read to succeed, show the new container ID and same volume, then reload the saved incident.

## Files to open

| File | Explain |
| --- | --- |
| `frontend/app.js` | Form values go to `POST /api/incidents`. A status change sends `PATCH`. Responses are rendered as text and timestamps use the browser's local zone. |
| `frontend/default.conf` | The default site serves files and sends `/api/` requests to `api:8000` using Swarm DNS. |
| `api/app.py` | The routes validate fields and use parameterized SQL. State is written to PostgreSQL. Health checks make a database-backed query. |
| `stack.yml` and both Dockerfiles | Images are built and pushed ahead of deployment. The manager applies the desired state. The API is on two overlays, and only the frontend exposes an ingress port. |
| `database/10-incidents.sql` | PostgreSQL supplies ID, creation time and default status. The table lives on `incident-tracker_pgdata`. The app and database receive the password through a Docker secret file. |

## Likely course questions

| Question | Short answer |
| --- | --- |
| What is the difference between an image and a container? (02 Docker) | A Dockerfile creates an image. A container runs an instance of that image. Swarm starts containers to execute tasks. |
| What is a service, task and node? (04 Docker Swarm) | A service describes desired state, a task is one scheduled instance of that service, and a node runs Docker and participates in the Swarm. |
| What does Compose contribute here? (03 Docker Compose, 04 Swarm) | Both use YAML declarations. The stack deploy command sends the compatible service specifications to a Swarm manager and expects images to be built already. |
| How does traffic reach the API? (04 Docker Swarm) | Swarm DNS resolves the name `api` on the web overlay and the VIP distributes connections across the replicas. The API resolves `db` on the data overlay. |
| Why does state survive the database container? (02 Docker) | The named volume lives outside the container's writable layer. The placement label keeps PostgreSQL on the node with that volume. |
| Why use PostgreSQL? (05 NoSQL) | A structured incident record fits a relational table with constraints and transactional writes. |
| What is transferable to Kubernetes? (06 Kubernetes) | Desired replicas, scheduling, internal service discovery and persistent storage are shared concepts. A Kubernetes Deployment normally manages Pods and a Swarm service manages tasks. |
| Where does Cloudflare run the app? | Containers run on the manager. Cloudflare forwards HTTPS to the running frontend through a connector on that host. |

After the demo, stop the tunnel with **Ctrl+C** in its terminal.
