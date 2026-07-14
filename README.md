# Code Runner

An online code editor and execution environment built with React and FastAPI. Write Python code in the browser and run it inside isolated Docker containers with real-time output streaming.

I built this project to learn about containerized code execution, WebSocket-based real-time communication, and secure sandboxing using Docker.

## Features

- **Monaco Code Editor** — Same editor used in VS Code, with syntax highlighting, autocomplete, and bracket colorization
- **Real-time Execution** — Code output is streamed live via WebSockets, not returned after completion
- **Interactive stdin** — Programs that need user input can receive it in real-time through the browser
- **Sandboxed Containers** — Each execution runs in an isolated Docker container with memory (128MB), CPU (0.5 cores), and process limits
- **Resizable Panels** — Drag the divider to resize the editor and output panels
- **Keyboard Shortcut** — Press `Ctrl+Enter` to run code instantly

## Tech Stack

| Layer | Technology |
|---|---|
| **Frontend** | React 19, Vite, Monaco Editor, WebSocket API |
| **Backend** | Python, FastAPI, asyncio, Docker |
| **Infrastructure** | Docker Compose, isolated sandbox containers |

## Architecture

```
┌─────────────────┐       WebSocket        ┌──────────────────┐       docker run       ┌──────────────────┐
│                 │  ──────────────────►   │                  │  ──────────────────►   │                  │
│  React Frontend │                        │  FastAPI Backend  │                        │  Sandbox         │
│  (Monaco Editor)│  ◄──────────────────   │  (Python)         │  ◄──────────────────   │  Container       │
│                 │    stdout/stderr stream │                  │    stdout/stderr        │  (Python 3.11)   │
└─────────────────┘                        └──────────────────┘                        └──────────────────┘
```

1. User writes Python code in the Monaco editor
2. On clicking **Run**, the code is sent to the FastAPI backend via WebSocket
3. Backend saves the code to a temp file and spins up a Docker container with resource limits
4. The container runs the code with `--network none`, `--read-only`, and `--cap-drop ALL` flags for security
5. stdout/stderr is streamed back to the browser in real-time
6. The container is automatically removed after execution (`--rm`)

## Security Measures

- **Network isolation** — Containers have no outbound network access (`--network none`)
- **Resource limits** — Memory (128MB), CPU (0.5 cores), and process count (50) are capped per container
- **Read-only filesystem** — Container root filesystem is read-only
- **Privilege restrictions** — All Linux capabilities are dropped, privilege escalation is disabled
- **Concurrency control** — Semaphore limits max concurrent containers to prevent host exhaustion
- **Timeout enforcement** — Two-layer timeout: inner (`timeout` command) and outer (`asyncio.wait_for`) as a safety net

## Getting Started

### Using Docker Compose (recommended)

```bash
docker compose up --build
```

Frontend will be at http://localhost and backend at http://localhost:8000

### Running Locally (for development)

```bash
# start the backend
cd backend
pip install -r requirements.txt
uvicorn main:app --host 0.0.0.0 --port 8000 --loop asyncio

# in another terminal, start the frontend
cd frontend
npm install
npm run dev
```

> **Note:** Make sure Docker Desktop is running before starting the backend.

## Project Structure

```
code-runner/
├── frontend/               # React + Vite frontend
│   └── src/
│       ├── components/     # Header, CodeEditor, OutputPanel
│       ├── hooks/          # useCodeExecution custom hook
│       ├── App.jsx         # Main app layout with resizable panels
│       ├── App.css         # Component styles
│       └── index.css       # Global styles and CSS variables
├── backend/                # FastAPI backend server
│   ├── main.py             # API endpoints, WebSocket handler, Docker execution
│   ├── Dockerfile          # Backend container config
│   └── requirements.txt    # Python dependencies
├── docker/                 # Sandbox container Dockerfile
├── docker-compose.yml      # Multi-service orchestration
└── start.ps1               # Windows dev startup script
```

## Key Implementation Details

- **Custom React Hook** (`useCodeExecution`) — Encapsulates all WebSocket connection management, message parsing, and execution state, keeping the main App component clean
- **Async Subprocess Management** — Uses `asyncio.create_subprocess_exec` for non-blocking Docker process control with concurrent stream readers for stdout/stderr
- **Two-layer Timeout** — Inner timeout inside the container (`timeout` command) + outer timeout on the host (`asyncio.wait_for`) ensures containers can never run indefinitely

## Future Improvements

- Add support for more languages (JavaScript, C++, Java)
- Add user authentication and execution history
- Dark/light theme toggle
- Deploy on cloud with Kubernetes
