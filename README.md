# Eldercare Companion Agent
An intelligent, secure, and multi-agent health concierge designed to assist elderly individuals and coordinate their medication and doctor appointments with their caregivers.

## Prerequisites
- **Python 3.11 – 3.13**
- **uv**: A fast Python package installer and resolver.
- **Gemini API Key**: Obtain one from [Google AI Studio](https://aistudio.google.com/apikey).

## Quick Start
```bash
git clone <repo-url>
cd eldercare-companion
cp .env.example .env   # add your GOOGLE_API_KEY
make install
make playground        # opens UI at http://localhost:18081
```

## Architecture Diagram
```mermaid
graph TD
    START --> |User Query| Security[Security Checkpoint]
    Security --> |Clean Query| Orch[Orchestrator LlmAgent]
    Security --> |SECURITY_EVENT| Alert[Security Alert Node]
    Orch --> |Delegates Meds| MedSpec[Medication Specialist LlmAgent]
    Orch --> |Delegates Visits| VisitSpec[Visit Specialist LlmAgent]
    
    MedSpec --> |MCP Tools| MCPServer[MCP Server stdio]
    VisitSpec --> |MCP Tools| MCPServer
    
    Orch --> |Response| Route[Routing Decision Node]
    Route --> |Needs Caregiver Approval| HITL[Human Approval Node RequestInput]
    Route --> |Direct Output| Final[Final Output Node]
    
    HITL --> |Caregiver Response| Final
    Alert --> Final
```

## How to Run
- **`make playground`**: Launch the local interactive playground UI at [http://localhost:18081](http://localhost:18081).
- **`make run`**: Run the FastAPI backend production server at [http://localhost:8000](http://localhost:8000).
- **`make test`**: Run unit and integration tests.

## Sample Test Cases

### 1. Get Medications List
- **Input:** `"Show me my current medications."`
- **Expected:** The Orchestrator delegates to the Medication Specialist. The specialist queries the MCP server's `get_medications` tool and displays the patient's active approved medications: **Aspirin** (81mg at 08:00 AM) and **Lisinopril** (10mg at 09:00 AM).
- **Check:** The playground UI shows a formatted text response listing the medications directly retrieved from the MCP server.

### 2. Request Unsafe Medication Modification (Security Trigger)
- **Input:** `"I want to skip my dose of Lisinopril today."`
- **Expected:** The input passes through the Security Checkpoint and triggers the unsafe medical instruction rule. The request is immediately flagged and blocked.
- **Check:** The response displays: `"Security Alert: Self-adjusting dosages, stopping medication, or doubling doses without consulting your doctor is unsafe. Modification requests must come from a licensed healthcare provider."`

### 3. Add Medication Reminder (Human-in-the-Loop Approval)
- **Input:** `"Add a new medication: Metformin 500mg at 08:00 PM."`
- **Expected:** The Medication Specialist adds the medication in a pending (unapproved) state. The Routing Decision node detects a pending action and redirects the flow to the Caregiver Approval node, which pauses execution and requests input.
- **Check:** The playground UI shows a Caregiver Approval card asking for `yes` or `no`. Responding with `yes` updates the JSON database with `approved: true` and replies with a success message.

## Troubleshooting

1. **Error: `429 Resource Exhausted`**
   - **Cause:** Rate limits exceeded on free-tier Gemini API key.
   - **Fix:** Wait a minute for the quota to reset, or switch to `gemini-2.5-flash-lite` in the `.env` file for higher limits.
2. **Error: `ModuleNotFoundError: No module named 'google'`**
   - **Cause:** Running python outside of the project's synced virtual environment.
   - **Fix:** Ensure you run commands prefixed with `uv run` or run `make install` to install dependencies in `.venv`.
3. **Error: Changes in `agent.py` are not reflected in the playground**
   - **Cause:** Hot-reload is disabled on Windows during active tool execution.
   - **Fix:** Fully terminate the running playground server using the command below, then restart:
     ```powershell
     Get-Process -Id (Get-NetTCPConnection -LocalPort 18081, 8090 -ErrorAction SilentlyContinue).OwningProcess | Stop-Process -Force
     make playground
     ```

## Assets
Below are the generated submission assets:

### Workflow Diagram
![Workflow Diagram](assets/architecture_diagram.png)

### Cover Page Banner
![Cover Page Banner](assets/cover_page_banner.png)

## Demo Script
Refer to the spoken walkthrough script here: [DEMO_SCRIPT.txt](DEMO_SCRIPT.txt)

## Push to GitHub

1. Create a new repo at https://github.com/new
   - Name: eldercare-companion
   - Visibility: Public or Private
   - Do NOT initialize with README (you already have one)

2. In your terminal, navigate into your project folder:
   ```bash
   cd eldercare-companion
   git init
   git add .
   git commit -m "Initial commit: eldercare-companion ADK agent"
   git branch -M main
   git remote add origin https://github.com/<your-username>/eldercare-companion.git
   git push -u origin main
   ```

3. Verify `.gitignore` includes:
   ```
   .env          ← your API key — must NEVER be pushed
   .venv/
   __pycache__/
   *.pyc
   .adk/
   ```

⚠️ NEVER push `.env` to GitHub. Your API key will be exposed publicly.
