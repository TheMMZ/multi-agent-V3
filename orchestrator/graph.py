from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver
from orchestrator.state import AgentState

# Agent nodes
from agents.conceiver import conceiver_node
from agents.developer import developer_node
from agents.tester import tester_node
from agents.deployer import deployer_node
from agents.reviewer import plan_approval_node, tester_review_node, developer_fix_node

# ── Routing helpers ──────────────────────────────────────────────────────

MAX_FIX_ITERATIONS = 3


def route_after_conceiver(state: AgentState) -> str:
    """After the Conceiver, pause for human approval in 'limited' mode."""
    mode = state.get("access_mode", "no_human")
    if mode == "limited":
        return "plan_approval"
    return "developer"


def route_after_tester(state: AgentState) -> str:
    """
    After the Tester:
    - full_access  → send to human review
    - limited/no_human → if tests passed go to deployer, else auto-fix (capped)
    """
    mode = state.get("access_mode", "no_human")
    errors = state.get("errors", [])
    iteration = state.get("iteration_count", 0)

    if mode == "full_access" and errors:
        return "tester_review"

    # Auto-loop for non-human modes (with cap)
    if errors and iteration < MAX_FIX_ITERATIONS:
        return "developer_fix"

    return "deployer"


def route_after_review(state: AgentState) -> str:
    """After human review, send to developer_fix to apply corrections."""
    return "developer_fix"


def route_after_fix(state: AgentState) -> str:
    """After a developer fix, re-run the tester to validate."""
    return "tester"


# ── Graph builder ────────────────────────────────────────────────────────

def build_graph():
    workflow = StateGraph(AgentState)

    # Core agent nodes
    workflow.add_node("conceiver", conceiver_node)
    workflow.add_node("developer", developer_node)
    workflow.add_node("tester", tester_node)
    workflow.add_node("deployer", deployer_node)

    # Human-in-the-loop / fix nodes
    workflow.add_node("plan_approval", plan_approval_node)
    workflow.add_node("tester_review", tester_review_node)
    workflow.add_node("developer_fix", developer_fix_node)

    # Entry
    workflow.set_entry_point("conceiver")

    # Conceiver → conditional (limited mode pauses for approval)
    workflow.add_conditional_edges(
        "conceiver",
        route_after_conceiver,
        {"plan_approval": "plan_approval", "developer": "developer"},
    )

    # Plan approval → developer
    workflow.add_edge("plan_approval", "developer")

    # Developer → tester
    workflow.add_edge("developer", "tester")

    # Tester → conditional (full_access → review, else deployer/fix)
    workflow.add_conditional_edges(
        "tester",
        route_after_tester,
        {
            "tester_review": "tester_review",
            "developer_fix": "developer_fix",
            "deployer": "deployer",
        },
    )

    # Human review → developer fix
    workflow.add_conditional_edges(
        "tester_review",
        route_after_review,
        {"developer_fix": "developer_fix"},
    )

    # Developer fix → tester (re-validate)
    workflow.add_conditional_edges(
        "developer_fix",
        route_after_fix,
        {"tester": "tester"},
    )

    # Deployer → END
    workflow.add_edge("deployer", END)

    # Checkpointer
    checkpointer = MemorySaver()
    app = workflow.compile(checkpointer=checkpointer)

    return app
