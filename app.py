"""
Multi-Agent Pipeline — Flask + SocketIO Web Server
====================================================
Serves the frontend and exposes WebSocket events to run the LangGraph
pipeline with real-time agent progress and human-in-the-loop review.

Run:
    python app.py
"""

import os
import threading

from flask import Flask, send_from_directory
from flask_socketio import SocketIO, emit

from orchestrator.graph import build_graph
from agents.reviewer import set_socketio, set_review_response

# ── Flask App ──────────────────────────────────────────────────────────
app = Flask(__name__, static_folder="static")
app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "multi-agent-secret")
socketio = SocketIO(app, cors_allowed_origins="*", async_mode="threading")

# Inject the SocketIO instance into the reviewer module so it can emit events
set_socketio(socketio)


# ── Static routes ──────────────────────────────────────────────────────
@app.route("/")
def index():
    return send_from_directory("static", "index.html")

@app.route("/open-project/<path:project_path>")
def open_project(project_path):
    """Opens the generated project directory in the OS file explorer."""
    # Ensure it's absolute
    abs_path = os.path.abspath(project_path)
    if os.path.isdir(abs_path):
        import platform
        try:
            if platform.system() == "Windows":
                os.startfile(abs_path)
            elif platform.system() == "Darwin":
                import subprocess
                subprocess.run(["open", abs_path])
            else:
                import subprocess
                subprocess.run(["xdg-open", abs_path])
            return {"status": "opened"}
        except Exception as e:
            return {"status": "error", "message": str(e)}, 500
    return {"status": "error", "message": "Directory not found"}, 404

# ── SocketIO Events ───────────────────────────────────────────────────

@socketio.on("start_pipeline")
def handle_start_pipeline(data):
    """
    Receives { prompt: str, mode: str } from the client and runs the
    LangGraph pipeline in a background thread so the server stays responsive.
    """
    prompt = data.get("prompt", "")
    mode = data.get("mode", "no_human")

    if not prompt:
        emit("pipeline_error", {"error": "Prompt cannot be empty."})
        return

    # Run in a background thread to avoid blocking SocketIO
    thread = threading.Thread(
        target=_run_pipeline,
        args=(prompt, mode),
        daemon=True,
    )
    thread.start()


@socketio.on("human_review_response")
def handle_human_review(data):
    """
    The user submitted a review decision from the modal.
    data = { action: "approve"|"edit", content: str }
    """
    set_review_response(data)


# ── Pipeline runner (background thread) ───────────────────────────────

def _run_pipeline(prompt: str, mode: str):
    """
    Build a fresh graph, stream it, and emit progress events.
    """
    try:
        graph = build_graph()
        thread_config = {"configurable": {"thread_id": f"web_{threading.get_ident()}"}}

        initial_state = {
            "user_prompt": prompt,
            "architecture_specs": "",
            "mermaid_diagrams": "",
            "frontend_code": {},
            "backend_code": {},
            "test_reports": "",
            "deployment_files": {},
            "errors": [],
            # New fields
            "access_mode": mode,
            "human_feedback": "",
            "current_agent": "",
            "iteration_count": 0,
            "output_dir": "",
            "run_result": "",
            "run_success": False,
        }

        for event in graph.stream(initial_state, config=thread_config):
            for node_name, node_output in event.items():
                # Build a human-readable output summary for the chat
                output_summary = _summarise_node(node_name, node_output)

                socketio.emit("agent_update", {
                    "agent": node_name,
                    "status": "done",
                    "output": output_summary,
                })

        # Retrieve final state
        final = graph.get_state(thread_config).values

        summary_parts = []
        if final.get("mermaid_diagrams"):
            summary_parts.append(f"📐 Diagrams generated")
        if final.get("frontend_code"):
            summary_parts.append(f"🖼️ Frontend files: {', '.join(final['frontend_code'].keys())}")
        if final.get("backend_code"):
            summary_parts.append(f"⚙️ Backend files: {', '.join(final['backend_code'].keys())}")
        if final.get("deployment_files"):
            summary_parts.append(f"🐳 Deployment files: {', '.join(final['deployment_files'].keys())}")
        if final.get("errors"):
            summary_parts.append(f"⚠️ Remaining errors: {len(final['errors'])}")

        socketio.emit("pipeline_complete", {
            "summary": "\n".join(summary_parts) if summary_parts else "All done.",
            "output_dir": final.get("output_dir", ""),
        })

    except Exception as exc:
        socketio.emit("pipeline_error", {"error": str(exc)})


def _summarise_node(name: str, output: dict) -> str:
    """Create a concise chat message from a node's output dict."""
    if name == "conceiver":
        specs = output.get("architecture_specs", "")
        mermaid = output.get("mermaid_diagrams", "")
        return f"{specs}\n\n{mermaid}".strip() or "Architecture specs generated."

    if name == "developer":
        files = list(output.get("frontend_code", {}).keys()) + list(output.get("backend_code", {}).keys())
        code_preview = output.get("backend_code", {}).get("Application.java", "")
        preview = code_preview[:1500] + ("…" if len(code_preview) > 1500 else "")
        return f"Generated files: {', '.join(files)}\n\n{preview}" if files else "Code generated."

    if name == "tester":
        return output.get("test_reports", "Tests completed.")

    if name == "deployer":
        parts = []
        files = list(output.get("deployment_files", {}).keys())
        if files:
            parts.append(f"Deployment files generated: {', '.join(files)}")
        
        output_dir = output.get("output_dir", "")
        if output_dir:
            parts.append(f"\n📂 Exported to: {output_dir}")
            
        run_res = output.get("run_result", "")
        if run_res:
            parts.append(f"\n🚀 Local Run Results:\n{run_res}")
            
        return "\n".join(parts) if parts else "Deployment prepared."

    if name == "developer_fix":
        return "Developer applied fixes based on feedback."

    if name in ("plan_approval", "tester_review"):
        return output.get("human_feedback", "Review completed.")

    # Fallback
    return str(output)[:800]


# ── Entry point ────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("=" * 50)
    print("  Multi-Agent Pipeline — Web UI")
    print("  http://localhost:5000")
    print("=" * 50)
    socketio.run(app, host="0.0.0.0", port=5000, debug=True, allow_unsafe_werkzeug=True)
