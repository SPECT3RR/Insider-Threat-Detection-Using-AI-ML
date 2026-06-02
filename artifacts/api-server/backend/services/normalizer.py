"""
Windows Event normalization engine.
Converts Windows Event IDs and log entries into the model-compatible schema.
"""
import re
import hashlib
from datetime import datetime
from typing import Optional, Dict, Any, List

WINDOWS_EVENT_MAP: Dict[int, str] = {
    4624: "Successful Login",
    4625: "Unauthorized Access",
    4627: "Group Membership Information",
    4634: "Logoff",
    4647: "User Initiated Logoff",
    4648: "Explicit Credentials Login",
    4657: "Registry Value Modified",
    4663: "Object Access Attempt",
    4670: "Permissions Changed",
    4672: "Privilege Escalation",
    4673: "Privileged Service Called",
    4674: "Privileged Operation Attempted",
    4688: "Command Execution",
    4697: "Service Installed",
    4698: "Scheduled Task Created",
    4699: "Scheduled Task Deleted",
    4700: "Scheduled Task Enabled",
    4701: "Scheduled Task Disabled",
    4702: "Scheduled Task Updated",
    4719: "System Audit Policy Changed",
    4720: "User Added",
    4722: "User Account Enabled",
    4723: "Password Change Attempt",
    4724: "Password Reset",
    4725: "User Account Disabled",
    4726: "User Account Deleted",
    4728: "Group Membership Change",
    4729: "Member Removed from Group",
    4732: "Member Added to Security Group",
    4733: "Member Removed from Security Group",
    4738: "User Account Changed",
    4740: "Account Lockout",
    4756: "Member Added to Universal Group",
    4767: "Account Unlocked",
    4769: "Kerberos Service Ticket Request",
    4770: "Kerberos Service Ticket Renewed",
    4771: "Kerberos Pre-authentication Failed",
    4776: "Domain Account Authentication",
    4798: "User Local Group Membership Enumeration",
    4799: "Security-Enabled Local Group Membership Enumeration",
    5140: "Network Share Accessed",
    5145: "Network Share Checked",
    7034: "Service Crashed",
    7036: "Service State Changed",
    7040: "Service Start Type Changed",
    7045: "Service Installed",
}

AUDIT_LOG_MAP = {
    "user add": "User Added",
    "passwd change": "Password Change",
    "sudo": "Privilege Escalation",
    "root": "Privilege Escalation",
    "execve": "Command Execution",
    "command": "Command Execution",
}


def hash_username(username: str) -> str:
    if not username:
        return ""
    return hashlib.sha256(username.encode()).hexdigest()[:16]


def normalize_windows_event(event_data: Dict[str, Any]) -> Dict[str, Any]:
    event_id = int(event_data.get("EventID", event_data.get("event_id", 0)) or 0)
    timestamp_str = str(event_data.get("TimeCreated", event_data.get("timestamp", "")))
    username = str(event_data.get("SubjectUserName", event_data.get("username", "unknown")))
    process_name = str(event_data.get("NewProcessName", event_data.get("process_name", "")))
    pid = str(event_data.get("ProcessId", event_data.get("pid", "0")))
    component = str(event_data.get("Channel", event_data.get("component", "Security")))
    level = str(event_data.get("Level", event_data.get("level", "INFO")))

    if level.isdigit():
        level_map = {"0": "INFO", "1": "CRITICAL", "2": "ERROR", "3": "WARNING", "4": "INFO", "5": "DEBUG"}
        level = level_map.get(level, "INFO")

    event_template = WINDOWS_EVENT_MAP.get(event_id, "Uncategorized")
    if event_id == 0:
        event_template = _infer_template_from_content(str(event_data))

    try:
        dt = datetime.fromisoformat(timestamp_str.replace("Z", "+00:00"))
    except Exception:
        dt = datetime.utcnow()

    content_parts = []
    if process_name:
        content_parts.append(f"process={process_name}")
    if username and username != "unknown":
        content_parts.append(f"user={username}")
    if event_id:
        content_parts.append(f"eventid={event_id}")
    content = " ".join(content_parts) if content_parts else str(event_data)

    return {
        "Month": dt.strftime("%b"),
        "Date": str(dt.day),
        "Time": dt.strftime("%H:%M:%S"),
        "Level": level,
        "Component": component,
        "PID": pid,
        "Content": content,
        "EventId": f"E{event_id:04d}" if event_id else "E000",
        "EventTemplate": event_template,
        "Username": hash_username(username),
        "RawUsername": username,
    }


def normalize_csv_row(row: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    row = {k.strip(): v for k, v in row.items()}

    has_windows_fields = "EventID" in row or "event_id" in row or "EventId" in row
    if has_windows_fields:
        return normalize_windows_event(row)

    has_model_fields = all(f in row for f in ["Month", "Level", "Component", "Content"])
    if has_model_fields:
        return {
            "Month": str(row.get("Month", "Jan")),
            "Date": str(row.get("Date", "1")),
            "Time": str(row.get("Time", "00:00:00")),
            "Level": str(row.get("Level", "INFO")),
            "Component": str(row.get("Component", "Security")),
            "PID": str(row.get("PID", "0")),
            "Content": str(row.get("Content", "")),
            "EventId": str(row.get("EventId", row.get("EventID", "E000"))),
            "EventTemplate": str(row.get("EventTemplate", "Uncategorized")),
            "Username": hash_username(str(row.get("User", row.get("Username", "")))),
            "RawUsername": str(row.get("User", row.get("Username", "unknown"))),
        }

    content = " ".join(f"{k}={v}" for k, v in row.items())
    template = _infer_template_from_content(content)
    now = datetime.utcnow()
    return {
        "Month": now.strftime("%b"),
        "Date": str(now.day),
        "Time": now.strftime("%H:%M:%S"),
        "Level": "INFO",
        "Component": "Security",
        "PID": str(row.get("PID", row.get("pid", "0"))),
        "Content": content,
        "EventId": "E000",
        "EventTemplate": template,
        "Username": "",
        "RawUsername": "",
    }


def _infer_template_from_content(content: str) -> str:
    cl = content.lower()
    if "privilege" in cl or "sudo" in cl or "root" in cl or "elevation" in cl:
        return "Privilege Escalation"
    if "powershell" in cl or "execve" in cl or "cmd" in cl or "command" in cl:
        return "Command Execution"
    if "failed" in cl or "denied" in cl or "unauthorized" in cl or "invalid" in cl:
        return "Unauthorized Access"
    if "user add" in cl or "useradd" in cl or "adduser" in cl:
        return "User Added"
    if "group" in cl and ("add" in cl or "member" in cl):
        return "Group Membership Change"
    if "password" in cl or "passwd" in cl:
        return "Password Change"
    if "login" in cl or "logon" in cl or "authentication" in cl:
        return "Successful Login"
    if "logout" in cl or "logoff" in cl:
        return "Logoff"
    return "Uncategorized"


def generate_alert_description(event_template: str, content: str, risk_score: int) -> str:
    tl = event_template.lower()
    cl = content.lower()

    if "privilege escalation" in tl:
        base = "Privilege escalation detected"
        if "powershell" in cl:
            return f"{base}: PowerShell was launched with elevated privileges. Potential lateral movement or persistence mechanism. Risk score: {risk_score}."
        return f"{base}: A process or user obtained elevated system privileges outside of normal operational parameters. Risk score: {risk_score}."

    if "command execution" in tl:
        if "powershell" in cl and ("encoded" in cl or "base64" in cl or "-enc" in cl):
            return f"Obfuscated command execution detected: PowerShell was invoked with encoded arguments, a common evasion technique used in malware and insider attacks. Risk score: {risk_score}."
        if "powershell" in cl:
            return f"PowerShell execution detected with suspicious parameters. This activity may indicate scripted data exfiltration or system reconnaissance. Risk score: {risk_score}."
        return f"Suspicious command execution detected. An unauthorized or anomalous process was spawned outside of expected operational context. Risk score: {risk_score}."

    if "unauthorized access" in tl:
        return f"Unauthorized access attempt detected. Multiple failed authentication events suggest brute force activity or credential stuffing. Risk score: {risk_score}."

    if "user added" in tl:
        return f"New user account creation detected. Unexpected user creation may indicate privilege persistence or backdoor account setup. Risk score: {risk_score}."

    if "group membership" in tl:
        return f"Group membership modification detected. Unauthorized addition to privileged groups is a common insider threat technique for escalating access. Risk score: {risk_score}."

    if "password change" in tl:
        return f"Password modification event detected outside of normal change windows. May indicate credential takeover or account compromise. Risk score: {risk_score}."

    return f"Anomalous activity detected: {event_template}. Machine learning model flagged this event as potentially malicious with risk score {risk_score}. Manual investigation recommended."
