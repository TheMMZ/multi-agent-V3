import os
from dotenv import load_dotenv
from langchain_ollama import ChatOllama

# Load environment variables
load_dotenv()

def get_slm(model_name: str = "llama3") -> ChatOllama:
    """
    Initializes and returns the local SLM via Ollama.
    Allows passing different models (e.g., mistral) if needed.
    """
    base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
    
    return ChatOllama(
        model=model_name,
        base_url=base_url,
        temperature=0.2  # Low temperature for more deterministic/coding tasks
    )
