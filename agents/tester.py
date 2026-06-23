from orchestrator.state import AgentState
from agents.base_agent import get_slm
from langchain_core.messages import HumanMessage, SystemMessage

def tester_node(state: AgentState) -> dict:
    """
    Tester Agent:
    Generates unit tests and quality reports.
    Tech Stack: JUnit/Mockito (Spring Boot), Jasmine/Karma (Angular).
    Detects errors and provides actionable correction steps.
    """
    print("--- TESTER AGENT ---")
    slm = get_slm()
    
    frontend_code = state.get("frontend_code", {})
    backend_code = state.get("backend_code", {})
    
    system_instruction = (
        "You are a QA Automation Engineer. Generate unit tests for the provided code.\n"
        "Tech Stack: JUnit/Mockito for Spring Boot, Jasmine/Karma for Angular.\n"
        "If you find syntax errors or architectural flaws, start your response with 'STATUS: FAIL'.\n"
        "Otherwise, start your response with 'STATUS: PASS'.\n\n"
        "When reporting FAIL, list each issue as a numbered item with:\n"
        "- The file/component affected\n"
        "- A description of the issue\n"
        "- A suggested fix\n"
        "This structured output will be shown to a human reviewer."
    )
    
    user_prompt = f"Frontend Code:\n{frontend_code}\n\nBackend Code:\n{backend_code}"
    
    try:
        messages = [
            SystemMessage(content=system_instruction),
            HumanMessage(content=user_prompt)
        ]
        response = slm.invoke(messages)
        test_reports = response.content
        
        errors = []
        if test_reports.strip().startswith("STATUS: FAIL"):
            # Extract individual error lines for structured display
            lines = test_reports.split("\n")
            for line in lines:
                stripped = line.strip()
                if stripped and stripped[0].isdigit() and ("." in stripped[:4] or ")" in stripped[:4]):
                    errors.append(stripped)
            if not errors:
                errors.append("Tester Agent reported a FAIL status. Check test reports for details.")
    except Exception as e:
        test_reports = f"Error generating tests: {str(e)}"
        errors = [str(e)]

    return {
        "test_reports": test_reports,
        "errors": errors,
        "current_agent": "tester",
    }
