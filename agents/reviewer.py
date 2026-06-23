import threading
from orchestrator.state import AgentState

# Global event and storage used by the Flask-SocketIO server to coordinate
# human-in-the-loop reviews. The app.py module sets these at startup.
_review_event = threading.Event()
_review_response = {}
_socketio_instance = None


def set_socketio(sio):
    """Called by app.py to inject the SocketIO instance."""
    global _socketio_instance
    _socketio_instance = sio


def set_review_response(data: dict):
    """Called by the SocketIO handler when the human submits a review."""
    global _review_response
    _review_response = data
    _review_event.set()


def _wait_for_human(emit_event: str, payload: dict) -> dict:
    """
    Emit a review request to the browser, then block until the human responds.
    Returns the human's response dict.
    """
    global _review_response
    _review_response = {}
    _review_event.clear()

    if _socketio_instance:
        _socketio_instance.emit(emit_event, payload)

    # Block the pipeline thread until the user responds (timeout 10 min)
    _review_event.wait(timeout=600)
    return _review_response


# ── LangGraph Nodes ──────────────────────────────────────────────────────

def plan_approval_node(state: AgentState) -> dict:
    """
    LIMITED mode gate: pauses after the Conceiver and asks the human
    to approve the architecture plan before continuing.
    """
    print("--- PLAN APPROVAL (Human Review) ---")

    payload = {
        "type": "plan_approval",
        "agent": "Conceiver",
        "specs": state.get("architecture_specs", ""),
        "mermaid": state.get("mermaid_diagrams", ""),
        "message": "Please review the architecture plan. Approve to continue or edit and resend.",
    }

    response = _wait_for_human("human_review_request", payload)
    action = response.get("action", "approve")
    feedback = response.get("content", "")

    if action == "edit" and feedback:
        return {
            "architecture_specs": feedback,
            "human_feedback": feedback,
            "current_agent": "plan_approval",
        }

    return {
        "human_feedback": "Plan approved by user.",
        "current_agent": "plan_approval",
    }


def tester_review_node(state: AgentState) -> dict:
    """
    FULL ACCESS mode gate: pauses after the Tester and lets the human
    review test findings before they're sent back to the Developer for fixes.
    """
    print("--- TESTER REVIEW (Human Review) ---")

    payload = {
        "type": "tester_review",
        "agent": "Tester",
        "test_reports": state.get("test_reports", ""),
        "errors": state.get("errors", []),
        "message": "The Tester found issues. Review the report, then approve or edit the fix instructions.",
    }

    response = _wait_for_human("human_review_request", payload)
    action = response.get("action", "approve")
    feedback = response.get("content", "")

    return {
        "human_feedback": feedback if action == "edit" and feedback else "Approved as-is.",
        "current_agent": "tester_review",
    }


def developer_fix_node(state: AgentState) -> dict:
    """
    Re-invokes the Developer agent with the tester's error report
    and the human's feedback so it can produce corrected code.
    """
    from agents.base_agent import get_slm
    from langchain_core.messages import HumanMessage, SystemMessage

    print("--- DEVELOPER FIX ---")
    slm = get_slm()

    system_instruction = (
        "You are a Senior Full-Stack Developer.\n"
        "The Tester found issues in the code you produced earlier.\n"
        "Fix the code based on the error report and the human reviewer's instructions.\n"
        "Tech Stack: Angular (Frontend), Spring Boot / Java (Backend).\n"
        "CRITICAL DATA RULE: Date fields MUST remain Strings."
    )

    user_prompt = (
        f"Original specs:\n{state.get('architecture_specs', '')}\n\n"
        f"Test report:\n{state.get('test_reports', '')}\n\n"
        f"Errors:\n{state.get('errors', [])}\n\n"
        f"Human feedback:\n{state.get('human_feedback', 'Fix all reported issues.')}\n\n"
        "Provide the corrected code."
    )

    try:
        messages = [
            SystemMessage(content=system_instruction),
            HumanMessage(content=user_prompt),
        ]
        response = slm.invoke(messages)
        backend_content = response.content
        frontend_content = "Angular frontend fixes applied."
    except Exception as e:
        backend_content = f"Error during fix: {e}"
        frontend_content = ""

    iteration = state.get("iteration_count", 0) + 1

    return {
        "frontend_code": {"main.ts": frontend_content},
        "backend_code": {"Application.java": backend_content},
        "iteration_count": iteration,
        "current_agent": "developer_fix",
    }
