import asyncio
import logging
import os
import subprocess
import tempfile
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from slowapi.util import get_remote_address

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("code-runner")

SUBMISSIONS_DIR = Path(__file__).parent / "submissions"
SUBMISSIONS_DIR.mkdir(exist_ok=True)

SANDBOX_IMAGE = os.environ.get("SANDBOX_IMAGE", "code-runner")

# --- Timeouts -----------------------------------------------------------
# EXECUTION_TIMEOUT_SECONDS is how long the submitted program is allowed to
# run *inside* the container (enforced there via the `timeout` command).
# OUTER_TIMEOUT_SECONDS is how long we wait for the whole `docker run`
# invocation (container startup + execution + teardown) before giving up
# from the host side. The outer value must always exceed the inner value by
# a healthy margin, otherwise programs that would have finished within the
# inner limit get killed early by the outer one and misreported as timeouts.
EXECUTION_TIMEOUT_SECONDS = float(os.environ.get("EXECUTION_TIMEOUT_SECONDS", 5.0))
DOCKER_OVERHEAD_SECONDS = float(os.environ.get("DOCKER_OVERHEAD_SECONDS", 3.0))
OUTER_TIMEOUT_SECONDS = EXECUTION_TIMEOUT_SECONDS + DOCKER_OVERHEAD_SECONDS

# --- Limits ---------------------------------------------------------------
MAX_CODE_LENGTH = int(os.environ.get("MAX_CODE_LENGTH", 50_000))
MAX_CONCURRENT_EXECUTIONS = int(os.environ.get("MAX_CONCURRENT_EXECUTIONS", 5))
EXECUTIONS_PER_MINUTE = os.environ.get("EXECUTIONS_PER_MINUTE", "10/minute")

# --- CORS -------------------------------------------------------------
ALLOWED_ORIGINS = [
    origin.strip()
    for origin in os.environ.get("ALLOWED_ORIGINS", "http://localhost:5173,http://localhost").split(
        ","
    )
    if origin.strip()
]

docker_available: bool | None = None
execution_semaphore = asyncio.Semaphore(MAX_CONCURRENT_EXECUTIONS)

limiter = Limiter(key_func=get_remote_address)


def check_docker() -> bool:
    """Check whether the Docker daemon is reachable from this host."""
    try:
        result = subprocess.run(
            ["docker", "info"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        return result.returncode == 0
    except (subprocess.TimeoutExpired, FileNotFoundError) as e:
        logger.warning(f"Docker check failed: {e}")
        return False


@asynccontextmanager
async def lifespan(app: FastAPI):
    global docker_available
    docker_available = check_docker()
    if docker_available:
        logger.info("Docker is available")
    else:
        logger.warning("Docker daemon is not responding")
    yield


app = FastAPI(title="Code Runner API", version="1.1.0", lifespan=lifespan)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_middleware(SlowAPIMiddleware)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


class CodeRequest(BaseModel):
    code: str = Field(..., min_length=1, max_length=MAX_CODE_LENGTH)
    stdin: str = Field(default="", max_length=MAX_CODE_LENGTH)


class ExecuteResponse(BaseModel):
    execution_id: str
    stdout: str
    stderr: str
    time: float
    status: str


@app.get("/health")
async def health() -> dict:
    return {
        "status": "ok",
        "docker_available": docker_available,
        "max_concurrent_executions": MAX_CONCURRENT_EXECUTIONS,
    }


@app.post("/execute", response_model=ExecuteResponse)
@limiter.limit(EXECUTIONS_PER_MINUTE)
async def execute_code(request: Request, body: CodeRequest) -> ExecuteResponse:
    if not body.code.strip():
        raise HTTPException(status_code=400, detail="Code cannot be empty")

    if not docker_available:
        raise HTTPException(
            status_code=503,
            detail="Docker is not available. Please ensure Docker Desktop is running.",
        )

    # Bound how many sandbox containers can run at once, regardless of how
    # many requests arrive concurrently.
    async with execution_semaphore:
        return await _run_in_sandbox(body.code, body.stdin)


async def _run_in_sandbox(code: str, stdin: str = "") -> ExecuteResponse:
    execution_id: str = uuid.uuid4().hex[:8]
    temp_path: str | None = None

    try:
        fd, temp_path = tempfile.mkstemp(
            suffix=".py",
            prefix=f"submission_{execution_id}_",
            dir=str(SUBMISSIONS_DIR),
        )
        with os.fdopen(fd, "w") as f:
            f.write(code)

        container_name: str = f"runner-{execution_id}"
        start: float = time.time()

        proc = await asyncio.create_subprocess_exec(
            "docker",
            "run",
            "--rm",
            "-i",
            "--memory",
            "128m",
            "--cpus",
            "0.5",
            "--pids-limit",
            "50",
            "--network",
            "none",
            "--name",
            container_name,
            "--read-only",
            "--security-opt",
            "no-new-privileges:true",
            "--cap-drop",
            "ALL",
            "-v",
            f"{os.path.abspath(temp_path)}:/app/submission.py:ro",
            SANDBOX_IMAGE,
            "timeout",
            str(int(EXECUTION_TIMEOUT_SECONDS)),
            "python",
            "/app/submission.py",
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )

        stdin_bytes = stdin.encode() if stdin else None
        try:
            stdout, stderr = await asyncio.wait_for(
                proc.communicate(input=stdin_bytes), timeout=OUTER_TIMEOUT_SECONDS
            )
            elapsed = round(time.time() - start, 3)
            logger.info(f"Execution {execution_id} completed in {elapsed}s")

            # Exit code 124 is what the `timeout` command inside the
            # container returns when it had to kill the submitted program.
            status = "time_limit_exceeded" if proc.returncode == 124 else "success"

            return ExecuteResponse(
                execution_id=execution_id,
                stdout=stdout.decode(errors="replace"),
                stderr=stderr.decode(errors="replace"),
                time=elapsed,
                status=status,
            )

        except TimeoutError:
            # Backstop: the container ignored (or outlived) the inner
            # `timeout` command, so we forcibly tear it down from the host.
            logger.warning(
                f"Execution {execution_id} hit outer backstop timeout "
                f"({OUTER_TIMEOUT_SECONDS}s)"
            )
            proc.kill()
            await proc.wait()
            subprocess.run(
                ["docker", "kill", container_name],
                capture_output=True,
            )
            elapsed = round(time.time() - start, 3)
            return ExecuteResponse(
                execution_id=execution_id,
                stdout="",
                stderr="",
                time=elapsed,
                status="time_limit_exceeded",
            )

    finally:
        if temp_path and os.path.exists(temp_path):
            try:
                os.unlink(temp_path)
            except OSError as e:
                logger.warning(f"Failed to clean up {temp_path}: {e}")


# ---------------------------------------------------------------------------
# WebSocket — interactive execution (supports stdin / streaming output)
# ---------------------------------------------------------------------------

@app.websocket("/ws")
async def ws_execute(websocket: WebSocket):
    await websocket.accept()

    execution_id: str | None = None
    temp_path: str | None = None
    container_name: str | None = None

    try:
        msg = await websocket.receive_json()
        if msg.get("type") != "run":
            await websocket.send_json({"type": "error", "detail": "Expected 'run' message"})
            return

        code: str = msg.get("code", "")
        if not code.strip():
            await websocket.send_json({"type": "error", "detail": "Code cannot be empty"})
            return

        if not docker_available:
            await websocket.send_json(
                {"type": "error", "detail": "Docker is not available. Please ensure Docker Desktop is running."}
            )
            return

        execution_id = uuid.uuid4().hex[:8]
        container_name = f"runner-{execution_id}"

        fd, temp_path = tempfile.mkstemp(
            suffix=".py",
            prefix=f"submission_{execution_id}_",
            dir=str(SUBMISSIONS_DIR),
        )
        with os.fdopen(fd, "w") as f:
            f.write(code)

        async with execution_semaphore:
            proc = await asyncio.create_subprocess_exec(
                "docker",
                "run",
                "--rm",
                "-i",
                "--memory", "128m",
                "--cpus", "0.5",
                "--pids-limit", "50",
                "--network", "none",
                "--name", container_name,
                "--read-only",
                "--security-opt", "no-new-privileges:true",
                "--cap-drop", "ALL",
                "-e", "PYTHONUNBUFFERED=1",
                "-v", f"{os.path.abspath(temp_path)}:/app/submission.py:ro",
                SANDBOX_IMAGE,
                "timeout", str(int(EXECUTION_TIMEOUT_SECONDS)),
                "python", "/app/submission.py",
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )

        start = time.time()
        done_event = asyncio.Event()

        async def stream_reader(stream, event_type):
            try:
                while True:
                    data = await stream.read(4096)
                    if not data:
                        break
                    await websocket.send_json({
                        "type": event_type,
                        "data": data.decode(errors="replace"),
                    })
            except Exception:
                pass
            finally:
                if event_type == "stdout":
                    done_event.set()

        async def stdin_handler():
            try:
                while True:
                    msg = await websocket.receive_json()
                    if msg.get("type") == "stdin":
                        data = msg.get("data", "")
                        if proc.stdin and not proc.stdin.is_closing():
                            proc.stdin.write(data.encode())
                            await proc.stdin.drain()
            except (WebSocketDisconnect, Exception):
                pass

        stdout_task = asyncio.create_task(stream_reader(proc.stdout, "stdout"))
        stderr_task = asyncio.create_task(stream_reader(proc.stderr, "stderr"))
        stdin_task = asyncio.create_task(stdin_handler())

        try:
            await asyncio.wait_for(done_event.wait(), timeout=OUTER_TIMEOUT_SECONDS)
        except asyncio.TimeoutError:
            logger.warning(f"Execution {execution_id} timed out")

        elapsed = round(time.time() - start, 3)
        stdout_task.cancel()
        stderr_task.cancel()
        stdin_task.cancel()

        if proc.stdin and not proc.stdin.is_closing():
            proc.stdin.close()

        try:
            await proc.wait()
        except Exception:
            pass

        if proc.returncode == 124:
            status = "time_limit_exceeded"
        elif proc.returncode == 0:
            status = "success"
        else:
            status = "runtime_error"

        await websocket.send_json({
            "type": "done",
            "time": elapsed,
            "status": status,
        })

    except WebSocketDisconnect:
        logger.info(f"WebSocket client disconnected (execution {execution_id})")
    except Exception as e:
        logger.exception(f"WebSocket error (execution {execution_id})")
        try:
            await websocket.send_json({"type": "error", "detail": str(e)})
        except Exception:
            pass
    finally:
        if container_name:
            subprocess.run(["docker", "kill", container_name], capture_output=True)
        if temp_path and os.path.exists(temp_path):
            try:
                os.unlink(temp_path)
            except OSError as e:
                logger.warning(f"Failed to clean up {temp_path}: {e}")
