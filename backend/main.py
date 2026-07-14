import asyncio
import sys

# fix for windows subprocess
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

import logging
import os
import subprocess
import tempfile
import time
import uuid
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("code-runner")

# folder to store temp submission files
SUBMISSIONS_DIR = Path(__file__).parent / "submissions"
SUBMISSIONS_DIR.mkdir(exist_ok=True)

# config
SANDBOX_IMAGE = "code-runner"
EXECUTION_TIMEOUT = 5
OUTER_TIMEOUT = EXECUTION_TIMEOUT + 3
MAX_CODE_LENGTH = 50000
MAX_CONCURRENT = 5

docker_available = None
execution_semaphore = asyncio.Semaphore(MAX_CONCURRENT)

# TODO: add support for more languages
# TODO: maybe add user auth later


def check_docker():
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


app = FastAPI()


@app.on_event("startup")
async def startup():
    global docker_available
    docker_available = check_docker()
    if docker_available:
        logger.info("Docker is available")
    else:
        logger.warning("Docker is not running")


app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


class CodeRequest(BaseModel):
    code: str
    stdin: str = ""


class ExecuteResponse(BaseModel):
    execution_id: str
    stdout: str
    stderr: str
    time: float
    status: str


@app.get("/health")
async def health():
    return {
        "status": "ok",
        "docker_available": docker_available,
        "max_concurrent_executions": MAX_CONCURRENT,
    }


@app.post("/execute")
async def execute_code(request: Request, body: CodeRequest):
    if not body.code.strip():
        raise HTTPException(status_code=400, detail="Code cannot be empty")

    if not docker_available:
        raise HTTPException(
            status_code=503,
            detail="Docker is not available. Please ensure Docker Desktop is running.",
        )

    # limit concurrent executions
    async with execution_semaphore:
        return await run_in_sandbox(body.code, body.stdin)


async def run_in_sandbox(code, stdin=""):
    execution_id = uuid.uuid4().hex[:8]
    temp_path = None

    try:
        fd, temp_path = tempfile.mkstemp(
            suffix=".py",
            prefix=f"submission_{execution_id}_",
            dir=str(SUBMISSIONS_DIR),
        )
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(code)

        container_name = f"runner-{execution_id}"
        start = time.time()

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
            "-v", f"{os.path.abspath(temp_path)}:/app/submission.py:ro",
            SANDBOX_IMAGE,
            "timeout", str(EXECUTION_TIMEOUT),
            "python", "/app/submission.py",
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )

        stdin_bytes = stdin.encode() if stdin else None
        try:
            stdout, stderr = await asyncio.wait_for(
                proc.communicate(input=stdin_bytes), timeout=OUTER_TIMEOUT
            )
            elapsed = round(time.time() - start, 3)
            logger.info(f"Execution {execution_id} completed in {elapsed}s")

            # exit code 124 means timeout killed the process
            if proc.returncode == 124:
                status = "time_limit_exceeded"
            elif proc.returncode != 0:
                status = "runtime_error"
            else:
                status = "success"

            return ExecuteResponse(
                execution_id=execution_id,
                stdout=stdout.decode(errors="replace"),
                stderr=stderr.decode(errors="replace"),
                time=elapsed,
                status=status,
            )

        except asyncio.TimeoutError:
            logger.warning(f"Execution {execution_id} timed out")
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


# websocket endpoint for interactive execution with live streaming
@app.websocket("/ws")
async def ws_execute(websocket: WebSocket):
    await websocket.accept()

    execution_id = None
    temp_path = None
    container_name = None

    try:
        msg = await websocket.receive_json()
        if msg.get("type") != "run":
            await websocket.send_json({"type": "error", "detail": "Expected 'run' message"})
            return

        code = msg.get("code", "")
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
        with os.fdopen(fd, "w", encoding="utf-8") as f:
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
                "timeout", str(EXECUTION_TIMEOUT),
                "python", "/app/submission.py",
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )

            start = time.time()
            done_event = asyncio.Event()

            # read output from the container and send to client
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

            # handle stdin from the client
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
                await asyncio.wait_for(done_event.wait(), timeout=OUTER_TIMEOUT)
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
        logger.info(f"Client disconnected (execution {execution_id})")
    except Exception as e:
        logger.exception(f"WebSocket error (execution {execution_id})")
        try:
            await websocket.send_json({"type": "error", "detail": str(e)})
        except Exception:
            pass
    finally:
        # cleanup container and temp file
        if container_name:
            subprocess.run(["docker", "kill", container_name], capture_output=True)
        if temp_path and os.path.exists(temp_path):
            try:
                os.unlink(temp_path)
            except OSError as e:
                logger.warning(f"Failed to clean up {temp_path}: {e}")
