from typing import TypedDict, Dict, List

class AgentState(TypedDict):
    """The shared state for the LangGraph workflow."""
    user_prompt: str
    architecture_specs: str
    mermaid_diagrams: str
    frontend_code: Dict[str, str]
    backend_code: Dict[str, str]
    test_reports: str
    deployment_files: Dict[str, str]
    errors: List[str]
    # --- Web UI integration ---
    access_mode: str          # "full_access", "limited", or "no_human"
    human_feedback: str       # Stores the human's review response/edits
    current_agent: str        # Tracks which agent is currently running
    iteration_count: int      # Tracks tester↔developer fix loop count
    # --- File export & runner ---
    output_dir: str           # Absolute path to the exported project folder
    run_result: str           # stdout/stderr from the local run attempt
    run_success: bool         # Whether the app started successfully
