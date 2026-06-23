import os
import subprocess
import sys
import time

from orchestrator.state import AgentState
from agents.base_agent import get_slm
from langchain_core.messages import HumanMessage, SystemMessage
from utils.file_exporter import export_project, get_file_tree


def deployer_node(state: AgentState) -> dict:
    """
    Deployer Agent:
    1. Generates deployment configurations (Dockerfiles, docker-compose).
    2. Exports ALL generated files to disk under output/<project>/.
    3. Attempts to run the app locally.
    """
    print("--- DEPLOYER AGENT ---")
    slm = get_slm()

    specs = state.get("architecture_specs", "")

    # ── Step 1: Generate deployment configs via SLM ────────────────────
    system_instruction = (
        "You are a Senior DevOps Engineer.\n"
        "Generate deployment configurations based on the architecture.\n"
        "You MUST generate:\n"
        "1. A multi-stage Dockerfile for an Angular frontend.\n"
        "2. A multi-stage Dockerfile for a Spring Boot backend.\n"
        "3. A docker-compose.yml orchestrating frontend, backend, and database."
    )

    user_prompt = f"Specifications:\n{specs}"

    try:
        messages = [
            SystemMessage(content=system_instruction),
            HumanMessage(content=user_prompt),
        ]
        response = slm.invoke(messages)
        compose_content = response.content
    except Exception as e:
        compose_content = f"Error generating deployment: {str(e)}"

    deployment_files = {
        "docker-compose.yml": compose_content,
        "frontend.Dockerfile": "# Angular Dockerfile...",
        "backend.Dockerfile": "# Spring Boot Dockerfile...",
    }

    # ── Step 2: Export all files to disk ────────────────────────────────
    print("--- EXPORTING FILES TO DISK ---")
    output_dir = ""
    try:
        output_dir = export_project(
            user_prompt=state.get("user_prompt", "project"),
            frontend_code=state.get("frontend_code", {}),
            backend_code=state.get("backend_code", {}),
            deployment_files=deployment_files,
            architecture_specs=specs,
        )
        file_tree = get_file_tree(output_dir)
        try:
            print(f"Files exported to: {output_dir}")
            # Windows console might fail to print emojis/tree chars
            print(file_tree.encode("utf-8", "replace").decode("utf-8", "replace"))
        except Exception:
            pass # Ignore console print errors
            
    except Exception as e:
        file_tree = f"Export error: {e}"
        print(f"Export failed: {e}")

    # ── Step 3: Attempt to run the app locally ─────────────────────────
    print("--- ATTEMPTING LOCAL RUN ---")
    run_result = ""
    run_success = False

    if output_dir and os.path.isdir(output_dir):
        run_result, run_success = _try_run_app(output_dir)
    else:
        run_result = "Skipped: no output directory available."

    return {
        "deployment_files": deployment_files,
        "output_dir": output_dir,
        "run_result": run_result,
        "run_success": run_success,
        "current_agent": "deployer",
    }


# ── Local Runner ─────────────────────────────────────────────────────────

def _try_run_app(project_dir: str) -> tuple:
    """
    Detect the project type and attempt to run it.
    Returns (result_text, success_bool).

    Priority:
      1. index.html found         → Python HTTP server
      2. requirements.txt found   → pip install + python app.py
      3. package.json found       → npm install + npm start
      4. docker-compose.yml found → docker-compose up
      5. Fallback                 → simple HTTP server on project root
    """
    frontend_dir = os.path.join(project_dir, "frontend")
    backend_dir = os.path.join(project_dir, "backend")

    # ── Check for index.html (static site) ────────────────────────────
    index_paths = [
        os.path.join(frontend_dir, "index.html"),
        os.path.join(project_dir, "index.html"),
    ]
    for idx_path in index_paths:
        if os.path.isfile(idx_path):
            serve_dir = os.path.dirname(idx_path)
            return _run_http_server(serve_dir)

    # ── Check for Python project ──────────────────────────────────────
    py_indicators = [
        os.path.join(backend_dir, "requirements.txt"),
        os.path.join(project_dir, "requirements.txt"),
        os.path.join(backend_dir, "app.py"),
        os.path.join(backend_dir, "main.py"),
    ]
    for indicator in py_indicators:
        if os.path.isfile(indicator):
            return _run_python_app(backend_dir if os.path.isdir(backend_dir) else project_dir)

    # ── Check for Node.js project ─────────────────────────────────────
    node_indicators = [
        os.path.join(frontend_dir, "package.json"),
        os.path.join(project_dir, "package.json"),
    ]
    for indicator in node_indicators:
        if os.path.isfile(indicator):
            return _run_node_app(os.path.dirname(indicator))

    # ── Check for Docker ──────────────────────────────────────────────
    compose_path = os.path.join(project_dir, "docker-compose.yml")
    if os.path.isfile(compose_path):
        return _run_docker(project_dir)

    # ── Fallback: serve the project root as a static site ─────────────
    return _run_http_server(project_dir)


def _run_http_server(serve_dir: str) -> tuple:
    """Start a Python HTTP server on port 8080."""
    try:
        port = 8080
        proc = subprocess.Popen(
            [sys.executable, "-m", "http.server", str(port)],
            cwd=serve_dir,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0,
        )
        # Give it a moment to start
        time.sleep(2)

        if proc.poll() is not None:
            # Process already exited — failure
            _, stderr = proc.communicate(timeout=5)
            return (f"HTTP server failed to start:\n{stderr.decode(errors='replace')}", False)

        result = (
            f"✅ Static file server running!\n"
            f"📁 Serving: {serve_dir}\n"
            f"🌐 URL: http://localhost:{port}\n"
            f"⚠️  Process PID: {proc.pid} (stop manually with Ctrl+C or kill {proc.pid})"
        )
        return (result, True)

    except Exception as e:
        return (f"Failed to start HTTP server: {e}", False)


def _run_python_app(app_dir: str) -> tuple:
    """Install requirements and run the Python app."""
    results = []

    # Install requirements if present
    req_path = os.path.join(app_dir, "requirements.txt")
    if os.path.isfile(req_path):
        try:
            install = subprocess.run(
                [sys.executable, "-m", "pip", "install", "-r", req_path],
                cwd=app_dir,
                capture_output=True,
                text=True,
                timeout=60,
            )
            if install.returncode != 0:
                results.append(f"⚠️ pip install warnings:\n{install.stderr[:500]}")
            else:
                results.append("✅ Dependencies installed")
        except subprocess.TimeoutExpired:
            results.append("⚠️ pip install timed out")

    # Find the entry point
    entry = None
    for candidate in ["app.py", "main.py", "server.py", "run.py"]:
        if os.path.isfile(os.path.join(app_dir, candidate)):
            entry = candidate
            break

    if not entry:
        # Fallback to HTTP server
        results.append("No Python entry point found, falling back to HTTP server.")
        http_result, http_ok = _run_http_server(app_dir)
        results.append(http_result)
        return ("\n".join(results), http_ok)

    try:
        proc = subprocess.Popen(
            [sys.executable, entry],
            cwd=app_dir,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0,
        )
        time.sleep(3)

        if proc.poll() is not None:
            stdout, stderr = proc.communicate(timeout=5)
            output = stdout.decode(errors="replace") + stderr.decode(errors="replace")
            results.append(f"❌ App exited immediately:\n{output[:800]}")
            return ("\n".join(results), False)

        results.append(
            f"✅ Python app running!\n"
            f"📄 Entry: {entry}\n"
            f"⚠️  Process PID: {proc.pid}"
        )
        return ("\n".join(results), True)

    except Exception as e:
        results.append(f"❌ Failed to start: {e}")
        return ("\n".join(results), False)


def _run_node_app(app_dir: str) -> tuple:
    """Run npm install + npm start."""
    results = []

    try:
        install = subprocess.run(
            ["npm", "install"],
            cwd=app_dir,
            capture_output=True,
            text=True,
            timeout=120,
            shell=True,
        )
        if install.returncode != 0:
            results.append(f"⚠️ npm install issues:\n{install.stderr[:500]}")
        else:
            results.append("✅ npm install complete")
    except subprocess.TimeoutExpired:
        results.append("⚠️ npm install timed out")
    except FileNotFoundError:
        results.append("❌ npm not found — Node.js may not be installed")
        return ("\n".join(results), False)

    try:
        proc = subprocess.Popen(
            ["npm", "start"],
            cwd=app_dir,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            shell=True,
            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0,
        )
        time.sleep(5)

        if proc.poll() is not None:
            stdout, stderr = proc.communicate(timeout=5)
            output = stdout.decode(errors="replace") + stderr.decode(errors="replace")
            results.append(f"❌ npm start exited:\n{output[:800]}")
            return ("\n".join(results), False)

        results.append(f"✅ Node app running! PID: {proc.pid}")
        return ("\n".join(results), True)

    except Exception as e:
        results.append(f"❌ Failed to start Node app: {e}")
        return ("\n".join(results), False)


def _run_docker(project_dir: str) -> tuple:
    """Run docker-compose up -d."""
    try:
        result = subprocess.run(
            ["docker-compose", "up", "-d"],
            cwd=project_dir,
            capture_output=True,
            text=True,
            timeout=120,
            shell=True,
        )
        if result.returncode == 0:
            return (f"✅ Docker containers started!\n{result.stdout[:500]}", True)
        else:
            return (f"❌ docker-compose failed:\n{result.stderr[:500]}", False)

    except FileNotFoundError:
        return ("❌ docker-compose not found — Docker may not be installed.", False)
    except subprocess.TimeoutExpired:
        return ("⚠️ docker-compose up timed out after 120s.", False)
    except Exception as e:
        return (f"❌ Docker error: {e}", False)
