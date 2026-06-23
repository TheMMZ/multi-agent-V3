from orchestrator.state import AgentState
from agents.base_agent import get_slm
from langchain_core.messages import HumanMessage, SystemMessage

def conceiver_node(state: AgentState) -> dict:
    """
    Writer & Conceiver Agent:
    Analyzes the user's text prompt, generates functional and technical specifications,
    and proposes the architecture.
    Produces Mermaid.js diagrams and enforces string dates.
    """
    print("--- WRITER & CONCEIVER AGENT ---")
    slm = get_slm()
    prompt = state["user_prompt"]
    
    system_instruction = (
        "You are an Expert Software Architect. Analyze the user's prompt and generate:\n"
        "1. Functional and technical specifications.\n"
        "2. System architecture and data flow diagrams strictly using Mermaid.js text syntax.\n"
        "3. CRITICAL DATABASE RULE: When defining database schemas or entities, "
        "you MUST strictly specify that all dates are stored as strings (VARCHAR/String) "
        "rather than native date objects.\n"
        "Output your response clearly separating the specs from the Mermaid diagrams."
    )
    
    # In a full implementation, you would parse the output.
    # For this skeleton, we simulate the structure or pass it to the SLM.
    
    try:
        # Call the SLM
        messages = [
            SystemMessage(content=system_instruction),
            HumanMessage(content=prompt)
        ]
        response = slm.invoke(messages)
        content = response.content
        
        # Simple heuristic to extract mermaid if present, otherwise just pass the whole content
        mermaid_part = "No mermaid diagram found."
        specs_part = content
        if "```mermaid" in content:
            parts = content.split("```mermaid")
            specs_part = parts[0]
            # Extract everything until the next ```
            mermaid_part = "```mermaid" + parts[1].split("```")[0] + "```"
            
    except Exception as e:
        specs_part = f"Error generating specs: {str(e)}"
        mermaid_part = ""
    
    return {
        "architecture_specs": specs_part,
        "mermaid_diagrams": mermaid_part,
        "current_agent": "conceiver",
    }
