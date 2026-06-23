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
        "You are an Expert Software Developer.\n"
        "Based on the architecture specifications, generate the full application code.\n"
        "IMPORTANT: You MUST write the code for the requested tech stack (e.g. if the user asked for "
        "HTML/JS, do NOT write Java or Angular).\n"
        "CRITICAL FORMATTING: You must wrap EVERY file's code in a markdown block with the filename as the label. "
        "Example:\n"
        "```index.html\n<html>...</html>\n```\n"
        "```script.js\nconsole.log('hello');\n```"
    )
    
    user_prompt = f"Specifications:\n{specs}\n\nArchitecture:\n{mermaid}\n\nGenerate the complete source code files using markdown blocks."
    
    try:
        messages = [
            SystemMessage(content=system_instruction),
            HumanMessage(content=user_prompt)
        ]
        response = slm.invoke(messages)
        generated_code = response.content
    except Exception as e:
        generated_code = f"Error: {str(e)}"

    return {
        "frontend_code": {"generated_code": generated_code},
        "backend_code": {},  # file_exporter will parse all blocks from frontend_code into the directory
        "current_agent": "developer",
    }
