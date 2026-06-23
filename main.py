from orchestrator.graph import build_graph

def run():
    app = build_graph()
    
    # A thread ID is required by the checkpointer to keep track of this specific execution
    thread_config = {"configurable": {"thread_id": "project_1"}}
    
    initial_state = {
        "user_prompt": "Create a full-stack task management web application.",
        "architecture_specs": "",
        "mermaid_diagrams": "",
        "frontend_code": {},
        "backend_code": {},
        "test_reports": "",
        "deployment_files": {},
        "errors": []
    }
    
    print("========================================")
    print("Starting Multi-Agent System Pipeline...")
    print("========================================\n")
    
    # 1. Run the entire graph
    for event in app.stream(initial_state, config=thread_config):
        for key, value in event.items():
            print(f"[{key.upper()}] Node completed its tasks.")
            
    # Retrieve the final state from the checkpointer
    current_state = app.get_state(thread_config)
    state_values = current_state.values
    
    print("\n==============================")
    print("--- EXECUTION COMPLETE ---")
    print("==============================")
    
    print("\n[Mermaid Diagrams Generated]")
    print("----------------------------------------")
    print(state_values.get("mermaid_diagrams", "None"))
    print("----------------------------------------")
    
    print("\n[Database Specs (Verify Dates are Strings)]")
    print("----------------------------------------")
    print(state_values.get("architecture_specs", "None"))
    print("----------------------------------------")
    
    print("\n[Deployment Files Generated]")
    print("----------------------------------------")
    print(state_values.get("deployment_files", {}).keys())
    print("----------------------------------------")
    
    print("\n[Errors Detected by Tester]")
    print("----------------------------------------")
    print(state_values.get("errors", "None"))
    print("----------------------------------------")


if __name__ == "__main__":
    run()
