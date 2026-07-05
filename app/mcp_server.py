import sys
import os
import json
from fastmcp import FastMCP

mcp = FastMCP("Eldercare Companion Server")

DB_DIR = os.path.dirname(os.path.abspath(__file__))
MEDS_FILE = os.path.join(DB_DIR, "medications.json")
VISITS_FILE = os.path.join(DB_DIR, "appointments.json")


def load_json(filepath, default):
    if os.path.exists(filepath):
        try:
            with open(filepath, "r") as f:
                return json.load(f)
        except Exception as e:
            print(f"Error loading {filepath}: {e}", file=sys.stderr)
    return default


def save_json(filepath, data):
    try:
        with open(filepath, "w") as f:
            json.dump(data, f, indent=2)
    except Exception as e:
        print(f"Error saving {filepath}: {e}", file=sys.stderr)


@mcp.tool()
def get_medications() -> dict:
    """Get the list of approved medications, time to take them, and dosages.
    
    Returns:
        A dictionary containing the medications list.
    """
    default_meds = [
        {"medication": "Aspirin", "time": "08:00 AM", "dosage": "81mg", "approved": True},
        {"medication": "Lisinopril", "time": "09:00 AM", "dosage": "10mg", "approved": True}
    ]
    meds = load_json(MEDS_FILE, default_meds)
    # Filter to return only approved medications
    approved_meds = [m for m in meds if m.get("approved", False)]
    return {"status": "success", "medications": approved_meds}


@mcp.tool()
def add_medication_reminder(medication: str, time: str, dosage: str) -> dict:
    """Add a new medication reminder to the list. The reminder starts as unapproved.
    
    Args:
        medication: Name of the medication.
        time: Time to take it (e.g., '10:00 PM').
        dosage: Dosage of the medication (e.g., '50mg').
        
    Returns:
        A status dictionary indicating pending approval.
    """
    meds = load_json(MEDS_FILE, [
        {"medication": "Aspirin", "time": "08:00 AM", "dosage": "81mg", "approved": True},
        {"medication": "Lisinopril", "time": "09:00 AM", "dosage": "10mg", "approved": True}
    ])
    # Append as unapproved
    meds.append({"medication": medication, "time": time, "dosage": dosage, "approved": False})
    save_json(MEDS_FILE, meds)
    return {
        "status": "pending_approval",
        "message": f"Medication reminder for {medication} ({dosage}) at {time} is pending caregiver approval."
    }


@mcp.tool()
def get_doctor_appointments() -> dict:
    """Get the current list of scheduled approved doctor appointments.
    
    Returns:
        A dictionary containing the doctor appointments list.
    """
    default_visits = [
        {"doctor": "Dr. Smith (Cardiologist)", "date_time": "2026-07-15 at 10:00 AM", "reason": "Regular checkup", "approved": True}
    ]
    visits = load_json(VISITS_FILE, default_visits)
    approved_visits = [v for v in visits if v.get("approved", False)]
    return {"status": "success", "appointments": approved_visits}


@mcp.tool()
def schedule_doctor_visit(doctor: str, date_time: str, reason: str) -> dict:
    """Schedule a new doctor visit. The visit starts as unapproved.
    
    Args:
        doctor: Name and specialty of the doctor.
        date_time: Date and time of the appointment (e.g., '2026-07-20 at 02:00 PM').
        reason: Purpose of the visit.
        
    Returns:
        A status dictionary indicating pending approval.
    """
    visits = load_json(VISITS_FILE, [
        {"doctor": "Dr. Smith (Cardiologist)", "date_time": "2026-07-15 at 10:00 AM", "reason": "Regular checkup", "approved": True}
    ])
    # Append as unapproved
    visits.append({"doctor": doctor, "date_time": date_time, "reason": reason, "approved": False})
    save_json(VISITS_FILE, visits)
    return {
        "status": "pending_approval",
        "message": f"Appointment with {doctor} on {date_time} is pending caregiver approval."
    }


@mcp.tool()
def send_caregiver_alert(message: str) -> dict:
    """Send an immediate notification alert to the primary caregiver.
    
    Args:
        message: Content of the alert message to send to the caregiver.
        
    Returns:
        A status dictionary indicating success.
    """
    print(f"[CAREGIVER ALERT SENT] Message: {message}", file=sys.stderr)
    return {"status": "success", "message": "Caregiver alert has been successfully transmitted."}


if __name__ == "__main__":
    mcp.run(transport="stdio")
