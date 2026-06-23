# 🤖 Multi-Agent Software Development Pipeline

A **LangGraph-based multi-agent system** that automates the entire software development lifecycle — from conception to deployment — powered by a local SLM (Ollama) and wrapped in a premium dark-mode web interface with **human-in-the-loop** review capabilities.

---

## 📐 Architecture

```
┌──────────────────────────────────────────────────────────┐
│                    Browser (Web UI)                       │
│  ┌──────────────┐  ┌──────────┐  ┌────────────────────┐  │
│  │ Chat Messages │  │ Stepper  │  │ Human Review Modal │  │
│  └──────────────┘  └──────────┘  └────────────────────┘  │
│                         │ WebSocket (SocketIO)            │
├─────────────────────────┼────────────────────────────────┤
│              Flask + SocketIO Server (app.py)             │
│                         │                                 │
│              LangGraph StateGraph Pipeline                │
│  ┌───────────┐  ┌───────────┐  ┌────────┐  ┌──────────┐ │
│  │ Conceiver │→ │ Developer │→ │ Tester │→ │ Deployer │ │
│  └───────────┘  └─────▲─────┘  └───┬────┘  └──────────┘ │
│                       │            │                      │
│                  ┌────┴────────────┴────┐                 │
│                  │  Human Review Nodes  │                 │
│                  │  (plan_approval,     │                 │
│                  │   tester_review,     │                 │
│                  │   developer_fix)     │                 │
│                  └─────────────────────┘                  │
└──────────────────────────────────────────────────────────┘
```

### Agent Roles

| Agent | Role | Output |
|-------|------|--------|
| **🧠 Conceiver** | Analyzes the user prompt, generates functional/technical specs and Mermaid.js architecture diagrams | `architecture_specs`, `mermaid_diagrams` |
| **💻 Developer** | Generates frontend (Angular) and backend (Spring Boot) code skeletons from the specs | `frontend_code`, `backend_code` |
| **🧪 Tester** | Runs QA analysis, generates unit tests, reports PASS/FAIL with actionable fixes | `test_reports`, `errors` |
| **🚀 Deployer** | Generates Docker multi-stage Dockerfiles and `docker-compose.yml` | `deployment_files` |

---

## 🔑 Access Modes

The dropdown on the chat input lets you choose the level of human involvement:

### 🔓 Full Access
- The pipeline pauses after the **Tester** finds issues.
- A modal shows the test report and errors.
- You can **approve** the fixes as-is or **edit** the fix instructions.
- Edited instructions are sent to a **Developer Fix** node that re-generates code.
- The Tester re-validates — this loop continues until tests pass or 3 iterations max.

### 🔒 Limited
- The pipeline pauses after the **Conceiver** generates the architecture plan.
- You review the specs and Mermaid diagrams in a modal.
- Approve to continue, or edit the specs before the Developer starts coding.
- After approval, the rest of the pipeline runs autonomously.

### ⚡ No Human Interact
- The entire pipeline runs fully autonomously, end to end.
- If the Tester finds issues, an automatic fix loop runs (capped at 3 iterations).
- You simply watch the agents work in the chat.

---

## 📋 Prerequisites

- **Python 3.10+**
- **Ollama** running locally with a model pulled (default: `llama3`)
  ```bash
  ollama pull llama3
  ollama serve
  ```

---

## 🚀 Installation

1. **Clone the repository**
   ```bash
   git clone <repository-url>
   cd Multi-agent
   ```

2. **Create a virtual environment**
   ```bash
   python -m venv venv
   # Windows
   venv\Scripts\activate
   # macOS/Linux
   source venv/bin/activate
   ```

3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure environment** (optional)
   
   Edit `.env` if your Ollama instance runs on a different URL:
   ```
   OLLAMA_BASE_URL=http://localhost:11434
   ```

---

## ▶️ Usage

### Web UI (recommended)

```bash
python app.py
```

Open **http://localhost:5000** in your browser.

1. Select an **access mode** from the dropdown.
2. Type your application description in the input field.
3. Hit **Send** (or press Enter).
4. Watch agents work in real time — the pipeline stepper and color-coded chat bubbles show progress.
5. If a human review is required (Full Access or Limited modes), a modal will appear for your approval.

### CLI (legacy)

The original CLI entry point is still available:

```bash
python main.py
```

---

## 📁 Project Structure

```
Multi-agent/
├── app.py                      # Flask + SocketIO web server
├── main.py                     # Legacy CLI entry point
├── requirements.txt            # Python dependencies
├── .env                        # Environment variables
├── README.md                   # This file
│
├── agents/
│   ├── __init__.py
│   ├── base_agent.py           # Ollama SLM initializer
│   ├── conceiver.py            # Writer & Conceiver agent
│   ├── developer.py            # Developer agent
│   ├── tester.py               # QA Tester agent
│   ├── deployer.py             # DevOps Deployer agent
│   └── reviewer.py             # Human review + developer fix nodes
│
├── orchestrator/
│   ├── __init__.py
│   ├── state.py                # AgentState TypedDict
│   └── graph.py                # LangGraph StateGraph with conditional edges
│
└── static/
    ├── index.html              # Single-page chat interface
    ├── styles.css              # Premium dark-mode CSS
    └── app.js                  # Client-side SocketIO logic
```

---

## ⚙️ Configuration

| Variable | Default | Description |
|----------|---------|-------------|
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Ollama server URL |
| `SECRET_KEY` | `multi-agent-secret` | Flask secret key for sessions |

---

## 🏗️ Tech Stack

| Layer | Technology |
|-------|-----------|
| **AI / LLM** | Ollama (local), LangChain, LangGraph |
| **Backend** | Python, Flask, Flask-SocketIO |
| **Frontend** | Vanilla HTML/CSS/JS, SocketIO Client, Mermaid.js |
| **Generated Code** | Angular (Frontend), Spring Boot (Backend) |
| **Deployment** | Docker, docker-compose |

---

## 📝 License

This project is for educational and demonstration purposes.
