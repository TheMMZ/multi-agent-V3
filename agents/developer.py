from orchestrator.state import AgentState
from agents.base_agent import get_slm
from langchain_core.messages import HumanMessage, SystemMessage

def developer_node(state: AgentState) -> dict:
    """
    Developer Agent:
    Generates the application code based on the Conceiver's specs and structures the project.
    Tech Stack: Angular (Frontend), Spring Boot (Backend).
    Data Rule: Implements database entities and DTOs where date fields are represented as strings.
    """
    print("--- DEVELOPER AGENT ---")
    slm = get_slm()
    
    specs = state["architecture_specs"]
    mermaid = state["mermaid_diagrams"]
    
    system_instruction = (
        "You are a Senior Full-Stack Developer.\n"
        "Based on the provided specifications, generate the skeleton code.\n"
        "Tech Stack: Angular for Frontend, Spring Boot (Java) for Backend REST APIs.\n"
        "CRITICAL DATA RULE: You MUST implement database entities and DTOs where "
        "date fields are represented strictly as Strings, not date objects."
    )
    
    user_prompt = f"Specifications:\n{specs}\n\nArchitecture:\n{mermaid}\n\nGenerate the code skeleton."
    
    try:
        messages = [
            SystemMessage(content=system_instruction),
            HumanMessage(content=user_prompt)
        ]
        response = slm.invoke(messages)
        # In a real implementation, parse the output into files
        backend_content = response.content
        frontend_content = "Angular frontend generation simulated."
    except Exception as e:
        backend_content = f"Error: {str(e)}"
        frontend_content = ""

    return {
        "frontend_code": {"main.ts": frontend_content},
        "backend_code": {"Application.java": backend_content},
        "current_agent": "developer",
    }
