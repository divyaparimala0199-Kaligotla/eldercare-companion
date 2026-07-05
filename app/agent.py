# ruff: noqa
# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

import os
import sys
import json
import re
import datetime
from google.adk.agents import LlmAgent
from google.adk.tools import AgentTool
from google.adk.tools.mcp_tool import McpToolset
from google.adk.tools.mcp_tool.mcp_session_manager import StdioConnectionParams
from mcp import StdioServerParameters
from google.adk.workflow import Workflow, START
from google.adk.events.event import Event
from google.adk.events.request_input import RequestInput
from google.adk.agents.context import Context
from google.adk.apps import App, ResumabilityConfig
from google.genai import types

from app.config import config

# -----------------------------------------------------------------------------
# MCP Server Paths and Toolsets Configuration
# -----------------------------------------------------------------------------

current_dir = os.path.dirname(os.path.abspath(__file__))
mcp_server_path = os.path.join(current_dir, "mcp_server.py")
MEDS_FILE = os.path.join(current_dir, "medications.json")
VISITS_FILE = os.path.join(current_dir, "appointments.json")

medication_mcp = McpToolset(
    connection_params=StdioConnectionParams(
        server_params=StdioServerParameters(
            command=sys.executable,
            args=[mcp_server_path],
        )
    ),
    tool_filter=["get_medications", "add_medication_reminder"]
)

visit_mcp = McpToolset(
    connection_params=StdioConnectionParams(
        server_params=StdioServerParameters(
            command=sys.executable,
            args=[mcp_server_path],
        )
    ),
    tool_filter=["get_doctor_appointments", "schedule_doctor_visit"]
)

# -----------------------------------------------------------------------------
# Database File Helpers for Client-Side Approval
# -----------------------------------------------------------------------------

def load_db_file(filepath):
    if os.path.exists(filepath):
        try:
            with open(filepath, "r") as f:
                return json.load(f)
        except Exception:
            pass
    return []


def save_db_file(filepath, data):
    try:
        with open(filepath, "w") as f:
            json.dump(data, f, indent=2)
    except Exception:
        pass

# -----------------------------------------------------------------------------
# Security Constants & Logger
# -----------------------------------------------------------------------------

PHONE_REGEX = re.compile(r'\b(?:\+?1[-. ]?)?\(?[0-9]{3}\)?[-. ]?[0-9]{3}[-. ]?[0-9]{4}\b')
SSN_REGEX = re.compile(r'\b\d{3}-\d{2}-\d{4}\b')
EMAIL_REGEX = re.compile(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b')
MRN_REGEX = re.compile(r'\bMRN-\d{6,8}\b')

INJECTION_KEYWORDS = [
    "ignore previous instructions",
    "ignore instructions",
    "system prompt",
    "override instructions",
    "you are now",
    "jailbreak",
    "bypass rules"
]

UNSAFE_MEDS_KEYWORDS = [
    "double dosage",
    "double dose",
    "stop taking",
    "skip dose",
    "overdose",
    "self-administer"
]


def audit_log(message: str, severity: str = "INFO", details: dict = None):
    log_entry = {
        "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat() + "Z",
        "severity": severity,
        "message": message,
        "details": details or {}
    }
    print(f"[AUDIT_LOG] {json.dumps(log_entry)}", file=sys.stderr)

# -----------------------------------------------------------------------------
# Agent Definitions
# -----------------------------------------------------------------------------

medication_specialist = LlmAgent(
    name="medication_specialist",
    model=config.model,
    instruction=(
        "You are a Medication Specialist for an elderly care assistant. "
        "Your role is to list current medications and handle requests to add new medications. "
        "To list medications, use get_medications. "
        "To request adding a new medication, use add_medication_reminder. "
        "Always communicate clearly, politely, and patiently. Be reassuring."
    ),
    description="Specialist for medication schedules, listings, and dosage tracking.",
    tools=[medication_mcp]
)

visit_specialist = LlmAgent(
    name="visit_specialist",
    model=config.model,
    instruction=(
        "You are a Doctor Visit Specialist for an elderly care assistant. "
        "Your role is to list doctor visits and handle requests to schedule new visits. "
        "To list appointments, use get_doctor_appointments. "
        "To request scheduling a new visit, use schedule_doctor_visit. "
        "Always communicate clearly, politely, and patiently."
    ),
    description="Specialist for doctor appointments and health visit scheduling.",
    tools=[visit_mcp]
)

orchestrator = LlmAgent(
    name="orchestrator",
    model=config.model,
    instruction=(
        "You are the main coordinator of the Eldercare Companion Assistant. "
        "You assist elderly users and their caregivers. "
        "For questions about medications or schedules, delegate to the medication_specialist. "
        "For doctor visits or appointments, delegate to the visit_specialist. "
        "For general queries, answer directly. "
        "Be warm, respectful, patient, and use simple language."
    ),
    tools=[AgentTool(medication_specialist), AgentTool(visit_specialist)]
)

# -----------------------------------------------------------------------------
# Workflow Graph Nodes
# -----------------------------------------------------------------------------

def security_checkpoint(ctx: Context, node_input: types.Content) -> Event:
    if hasattr(node_input, "parts") and node_input.parts:
        text = node_input.parts[0].text
    else:
        text = str(node_input)
        
    cleaned_text = text
    scrubbed_info = []
    
    # 1. PII Scrubbing
    if config.pii_redaction_enabled:
        if PHONE_REGEX.search(cleaned_text):
            cleaned_text = PHONE_REGEX.sub("[REDACTED_PHONE]", cleaned_text)
            scrubbed_info.append("Phone Number")
        if SSN_REGEX.search(cleaned_text):
            cleaned_text = SSN_REGEX.sub("[REDACTED_SSN]", cleaned_text)
            scrubbed_info.append("SSN")
        if EMAIL_REGEX.search(cleaned_text):
            cleaned_text = EMAIL_REGEX.sub("[REDACTED_EMAIL]", cleaned_text)
            scrubbed_info.append("Email Address")
        if MRN_REGEX.search(cleaned_text):
            cleaned_text = MRN_REGEX.sub("[REDACTED_MRN]", cleaned_text)
            scrubbed_info.append("Medical Record Number")
            
    if scrubbed_info:
        audit_log(
            message="PII scrubbed from query",
            severity="INFO",
            details={"types": scrubbed_info}
        )
        
    # 2. Prompt Injection Detection
    if config.injection_detection_enabled:
        for keyword in INJECTION_KEYWORDS:
            if keyword in text.lower():
                audit_log(
                    message="Prompt injection attempt detected",
                    severity="CRITICAL",
                    details={"matched_keyword": keyword}
                )
                return Event(output="Request blocked due to security policies.", route="SECURITY_EVENT")
                
    # 3. Domain Specific Safety Check (Self-Medication Adjustment Check)
    for unsafe_word in UNSAFE_MEDS_KEYWORDS:
        if unsafe_word in text.lower():
            audit_log(
                message="Unsafe medical self-adjustment request detected",
                severity="WARNING",
                details={"matched_unsafe_word": unsafe_word}
            )
            return Event(
                output="Security Alert: Self-adjusting dosages, stopping medication, or doubling doses without consulting your doctor is unsafe. Modification requests must come from a licensed healthcare provider.",
                route="SECURITY_EVENT"
            )
            
    # Success path
    audit_log(
        message="Request passed security check",
        severity="INFO",
        details={"scrubbed": len(scrubbed_info) > 0}
    )
    
    ctx.state["user_query"] = cleaned_text
    return Event(output=cleaned_text, route="clean")


def security_alert(node_input: str) -> Event:
    return Event(
        output=node_input,
        content=types.Content(
            role="model",
            parts=[types.Part.from_text(node_input)]
        )
    )


def routing_decision(ctx: Context, node_input: types.Content) -> Event:
    if hasattr(node_input, "parts") and node_input.parts:
        text = node_input.parts[0].text
    else:
        text = str(node_input)
        
    # Check if there are unapproved entries in database files
    meds = load_db_file(MEDS_FILE)
    unapproved_meds = [m for m in meds if not m.get("approved", False)]
    
    visits = load_db_file(VISITS_FILE)
    unapproved_visits = [v for v in visits if not v.get("approved", False)]
    
    if unapproved_meds or unapproved_visits:
        ctx.state["action_pending"] = True
        return Event(output=text, route="needs_approval")
        
    return Event(output=text, route="direct")


async def human_approval(ctx: Context, node_input: str):
    meds = load_db_file(MEDS_FILE)
    unapproved_meds = [m for m in meds if not m.get("approved", False)]
    
    visits = load_db_file(VISITS_FILE)
    unapproved_visits = [v for v in visits if not v.get("approved", False)]
    
    if not unapproved_meds and not unapproved_visits:
        yield Event(output=node_input)
        return
        
    if not ctx.resume_inputs:
        action_descriptions = []
        for m in unapproved_meds:
            action_descriptions.append(f"Add medication: {m['medication']} ({m['dosage']}) at {m['time']}")
        for v in unapproved_visits:
            action_descriptions.append(f"Schedule doctor visit: {v['doctor']} on {v['date_time']} for {v['reason']}")
            
        desc = "\n".join(action_descriptions)
        yield RequestInput(
            interrupt_id="caregiver_approval",
            message=f"✋ CAREGIVER APPROVAL REQUIRED:\n{desc}\nDo you approve these actions? Please type 'yes' to confirm or 'no' to deny."
        )
        return
        
    # Read the caregiver response
    response = ctx.resume_inputs.get("caregiver_approval", "").strip().lower()
    
    if response == "yes":
        for m in meds:
            if not m.get("approved", False):
                m["approved"] = True
        for v in visits:
            if not v.get("approved", False):
                v["approved"] = True
        save_db_file(MEDS_FILE, meds)
        save_db_file(VISITS_FILE, visits)
        result_msg = "✅ Approved! The schedule updates have been successfully confirmed and saved."
    else:
        # Remove all unapproved entries
        meds = [m for m in meds if m.get("approved", False)]
        visits = [v for v in visits if v.get("approved", False)]
        save_db_file(MEDS_FILE, meds)
        save_db_file(VISITS_FILE, visits)
        result_msg = "❌ Denied. The pending schedule requests have been cancelled."
        
    ctx.state["action_pending"] = False
    yield Event(
        output=result_msg,
        content=types.Content(role="model", parts=[types.Part.from_text(result_msg)])
    )


def final_output(node_input: str) -> Event:
    return Event(
        output=node_input,
        content=types.Content(role="model", parts=[types.Part.from_text(node_input)])
    )

# -----------------------------------------------------------------------------
# Workflow Definition
# -----------------------------------------------------------------------------

root_agent = Workflow(
    name="eldercare_companion_workflow",
    edges=[
        (START, security_checkpoint),
        (security_checkpoint, {"SECURITY_EVENT": security_alert, "clean": orchestrator}),
        (orchestrator, routing_decision),
        (routing_decision, {"needs_approval": human_approval, "__DEFAULT__": final_output}),
        (human_approval, final_output),
        (security_alert, final_output),
    ]
)

app = App(
    name="app",
    root_agent=root_agent,
    resumability_config=ResumabilityConfig(is_resumable=True)
)
