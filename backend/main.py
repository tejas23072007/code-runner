import asyncio
import os
import subprocess
import tempfile
import uuid
import time
import logging
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("code-runner")

app = FastAPI(title="Code Runner API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

SUBMISSIONS_DIR = Path(__file__).parent / "submissions"
SUBMISSIONS_DIR.mkdir(exist_ok=True)

SANDBOX_IMAGE = "code-runner"
TIMEOUT_SECONDS = 2.0

docker_available: Optional[bool] = None


class CodeRequest(BaseModel):
    code: str


class ExecuteResponse(BaseModel):
    execution_id: str
    stdout: str
    stderr: str
    time: float
    status: str


@app.on_event("startup")
async def startup() -> None:
    global docker_available
    try:
        result = subprocess.run(
            ["docker", "info"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        docker_available = result.returncode == 0
        if docker_available:
            logger.info("Docker is available")
        else:
            logger.warning("Docker daemon is not responding")
    except (subprocess.TimeoutExpired, FileNotFoundError) as e:
        docker_available = False
        logger.warning(f"Docker check failed: {e}")


@app.get("/health")
async def health() -> dict:
    return {
        "status": "ok",
        "docker_available": docker_available,
    }


@app.post("/execute", response_model=ExecuteResponse)
async def execute_code(request: CodeRequest) -> ExecuteResponse:
    if not request.code.strip():
        raise HTTPException(status_code=400, detail="Code cannot be empty")

    if not docker_available:
        raise HTTPException(
            status_code=503,
            detail="Docker is not available. Please ensure Docker Desktop is running.",
        )

    execution_id: str = uuid.uuid4().hex[:8]
    temp_path: Optional[str] = None

    try:
        fd, temp_path = tempfile.mkstemp(
            suffix=".py",
            prefix=f"submission_{execution_id}_",
            dir=str(SUBMISSIONS_DIR),
        )
        with os.fdopen(fd, "w") as f:
            f.write(request.code)

        container_name: str = f"runner-{execution_id}"
        start: float = time.time()

        proc = await asyncio.create_subprocess_exec(
            "docker", "run", "--rm",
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
            "timeout", "5", "python", "/app/submission.py",
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )

        try:
            stdout, stderr = await asyncio.wait_for(
                proc.communicate(), timeout=TIMEOUT_SECONDS
            )
            elapsed = round(time.time() - start, 3)
            logger.info(f"Execution {execution_id} completed in {elapsed}s")

            return ExecuteResponse(
                execution_id=execution_id,
                stdout=stdout.decode(errors="replace"),
                stderr=stderr.decode(errors="replace"),
                time=elapsed,
                status="success",
            )

        except asyncio.TimeoutError:
            logger.warning(f"Execution {execution_id} timed out after {TIMEOUT_SECONDS}s")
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
