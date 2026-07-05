# Submission Writeup: Eldercare Companion

## Problem Statement
Caring for elderly family members involves tracking complex medication schedules and coordinating frequent doctor visits. Any mistakes in medication intake (dosages, timing) or appointment scheduling can lead to severe health consequences. Caregivers need a secure, automated way to manage these schedules while ensuring that all critical actions are approved by a human-in-the-loop (HITL) caregiver, and that the patient's privacy is preserved.

## Solution Architecture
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

## Concepts Used

1. **ADK Workflow Graph**: Defined in [app/agent.py](file:///c:/Users/DELL/Documents/adk-workspace/eldercare-companion/app/agent.py#L274-L287) to structure execution from `START` to `final_output` deterministically.
2. **LlmAgent**: Used for `orchestrator`, `medication_specialist`, and `visit_specialist` to perform natural language processing and task routing.
3. **AgentTool**: Declared in the `orchestrator`'s tools list to dynamically delegate requests to sub-agents while maintaining orchestration control.
4. **MCP Server**: Implemented in [app/mcp_server.py](file:///c:/Users/DELL/Documents/adk-workspace/eldercare-companion/app/mcp_server.py) to decouple tools from the agent runtime.
5. **Security Checkpoint**: Implemented as a custom FunctionNode in [app/agent.py](file:///c:/Users/DELL/Documents/adk-workspace/eldercare-companion/app/agent.py#L139-L199) to scrub PII and prevent jailbreaks.
6. **Agents CLI**: Project scaffolded and managed via CLI, with virtual environment dependencies pinned in [pyproject.toml](file:///c:/Users/DELL/Documents/adk-workspace/eldercare-companion/pyproject.toml).

## Security Design

- **PII Scrubbing**: Regex filters automatically replace SSNs, phone numbers, email addresses, and medical record numbers (MRNs) with tags (e.g., `[REDACTED_PHONE]`) to safeguard patient identity before sending prompts to the LLM.
- **Prompt Injection Defense**: Keyword lists detect common injection prompts (`"ignore instructions"`, `"bypass rules"`) and route directly to a fallback security node, preventing adversarial agent takeovers.
- **Unsafe Medication Modifications Check**: Scans for keywords like `"stop taking"` or `"double dose"` to prevent the agent from assisting with dangerous self-medication decisions.
- **Structured Audit Logging**: Writes structural JSON logs of every security decision to stderr, ensuring compliance and easy debugging.

## MCP Server Design
The Model Context Protocol (MCP) server runs as a separate stdio subprocess, exposing 5 crucial tools:
- **`get_medications`**: Fetches the active medications list.
- **`add_medication_reminder`**: Creates an unapproved reminder.
- **`get_doctor_appointments`**: Fetches the active doctor visits.
- **`schedule_doctor_visit`**: Schedules an unapproved visit.
- **`send_caregiver_alert`**: Directly alerts caregivers via logs.

## HITL Flow
Any modifying operations (adding medications or scheduling visits) require a human-in-the-loop (HITL) caregiver approval. The MCP server records the action with `approved=False`. The `routing_decision` node routes the session to the `human_approval` node, which yields a `RequestInput` card to pause execution. Once the caregiver types `yes`, the status changes to `approved=True` and the schedule is updated.

## Demo Walkthrough
- **Query 1:** `"What medications do I have?"` -> Orchestrator routes to Medication Specialist -> calls MCP -> outputs Aspirin and Lisinopril.
- **Query 2:** `"Double my dose of Aspirin."` -> Security Checkpoint blocks and outputs warning.
- **Query 3:** `"Add medication: Vitamin D 1000IU at 08:00 AM."` -> Sub-agent writes unapproved -> `routing_decision` redirects to `human_approval` -> Caregiver approves via UI -> Medication is saved and confirmed.

## Impact & Value Statement
The Eldercare Companion provides peace of mind for families. By automating reminder lookups and visit details while enforcing strict security controls and caregiver approval gates, the agent prevents errors, ensures medical safety, and maintains privacy compliance without adding technical overhead for the elderly patient.
