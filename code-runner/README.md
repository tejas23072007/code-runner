# Code Runner

A sandboxed, in-browser Python code execution environment. Users write code
in a Monaco-powered editor; the backend runs it inside an ephemeral,
resource-capped, network-isolated Docker container and streams the result
back.

## Architecture

```mermaid
flowchart LR
    A["React + Monaco\n(frontend)"] -- "POST /execute" --> B["FastAPI backend"]
    B -- "docker run --rm --network none\n--memory 128m --cpus 0.5 ..." --> C["Ephemeral sandbox\ncontainer"]
    C -- stdout / stderr --> B
    B -- JSON response --> A
    B -. "docker info" .-> D[(Docker daemon)]
```

Each run: the frontend POSTs the submitted code, the backend writes it to a
temp file, launches a brand-new locked-down container that mounts the file
read-only, waits for it to finish (or times it out), captures stdout/stderr,
and deletes the temp file. Nothing about a submission persists between runs.

## Security design

- **`--rm`** — every container is deleted immediately after it exits; nothing
  lingers on disk or in `docker ps`.
- **`--network none`** — submitted code has no outbound network access, so it
  can't exfiltrate data or attack other services.
- **`--memory 128m` / `--cpus 0.5` / `--pids-limit 50`** — caps what a single
  submission can consume. A module-level `asyncio.Semaphore`
  (`MAX_CONCURRENT_EXECUTIONS`) additionally caps how many containers can run
  *at once*, so a burst of requests can't exhaust the host even though each
  one individually is capped.
- **`--read-only` + `--cap-drop ALL` + `no-new-privileges`** — the container's
  root filesystem can't be written to, all Linux capabilities are dropped,
  and privilege escalation is disabled, shrinking the blast radius of a
  container escape.
- **Two-layer timeout** — the submitted program is wrapped in `timeout N`
  *inside* the container, and the host additionally wraps the whole `docker
  run` call in `asyncio.wait_for` as a backstop in case the container ignores
  or outlives the inner timeout.
- **Per-IP rate limiting** (`slowapi`) and a request body size cap
  (`MAX_CODE_LENGTH`) protect the `/execute` endpoint itself from abuse,
  independent of what's inside the sandbox.

### Known tradeoff

The backend mounts the host's Docker socket (`/var/run/docker.sock`) so it
can launch sandbox containers. This does **not** expose the socket to
submitted code — but it does mean that if the FastAPI process itself were
compromised (e.g. via a dependency vulnerability), the attacker would
effectively have root on the host, since anything that can talk to the
Docker socket can mount the host filesystem. This is a deliberate scope
tradeoff for a portfolio project, not an oversight. A production deployment
would likely replace this with gVisor- or Firecracker-based microVMs (e.g.
Fly.io Machines) or rootless Docker-in-Docker.

## Getting started

```bash
docker compose up --build
```

- Frontend: http://localhost
- Backend: http://localhost:8000
- Health check: http://localhost:8000/health

## Backend environment variables

| Variable | Default | Description |
|---|---|---|
| `SANDBOX_IMAGE` | `code-runner` | Docker image used to run submissions |
| `ALLOWED_ORIGINS` | `http://localhost:5173,http://localhost` | Comma-separated list of allowed CORS origins |
| `EXECUTION_TIMEOUT_SECONDS` | `5` | Max time the submitted program may run *inside* the container |
| `DOCKER_OVERHEAD_SECONDS` | `3` | Extra time allowed on top of the inner timeout for container start/stop overhead |
| `MAX_CONCURRENT_EXECUTIONS` | `5` | Max number of sandbox containers running at once |
| `EXECUTIONS_PER_MINUTE` | `10/minute` | Per-IP rate limit on `/execute` |
| `MAX_CODE_LENGTH` | `50000` | Max characters accepted per submission |

Copy `backend/.env.example` and `frontend/.env.example` to `.env` files to
customize locally.

## Running the backend tests

```bash
cd backend
pip install -r requirements.txt -r requirements-dev.txt
pytest -v
```

The one true end-to-end test (`test_execute_runs_code_when_docker_available`)
auto-skips in environments without Docker access, such as most CI runners
without Docker-in-Docker configured, so it won't fail the build there —
everything else runs against the FastAPI app directly with Docker mocked out.

## Linting / formatting

```bash
cd backend
ruff check .
black --check .
```

## Roadmap

- Stream stdout via WebSocket/SSE instead of request/response, so long-running
  programs show output as it's produced
- Additional language sandboxes (Node.js, Go) alongside Python
- Execution history backed by the existing `submissions_data` volume
- Auth for multi-user / hosted deployments
