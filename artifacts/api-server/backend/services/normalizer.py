"""
Windows Event normalization engine.
Converts Windows Event IDs and log entries into the model-compatible schema.
"""
import re
import hashlib
from datetime import datetime
from typing import Optional, Dict, Any, List
from xml.etree import ElementTree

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
    xml_fields = _windows_xml_fields(str(event_data.get("Xml", "")))
    merged = {**xml_fields, **event_data}
    raw_event_id = event_data.get("EventID", event_data.get("event_id", 0))
    event_id_match = re.search(r"\d+", str(raw_event_id or "0"))
    event_id = int(event_id_match.group(0)) if event_id_match else 0
    timestamp_str = str(merged.get("TimeCreated", merged.get("timestamp", "")))
    username = str(
        merged.get(
            "SubjectUserName",
            merged.get("TargetUserName", merged.get("username", merged.get("UserId", "unknown"))),
        )
    )
    process_name = str(
        merged.get("NewProcessName", merged.get("ProcessName", merged.get("process_name", "")))
    )
    pid = str(
        merged.get(
            "NewProcessId",
            merged.get("ProcessId", merged.get("ExecutionProcessID", merged.get("pid", "0"))),
        )
    )
    component = str(
        merged.get(
            "Channel",
            merged.get("ProviderName", merged.get("component", "Security")),
        )
    )
    level = str(merged.get("Level", merged.get("level", "INFO")))

    if level.isdigit():
        level_map = {"0": "INFO", "1": "CRITICAL", "2": "ERROR", "3": "WARNING", "4": "INFO", "5": "DEBUG"}
        level = level_map.get(level, "INFO")

    event_template = WINDOWS_EVENT_MAP.get(event_id)
    if event_template is None:
        event_template = _infer_template_from_content(
            str(merged.get("Message", merged.get("Content", event_data)))
        )

    try:
        dt = datetime.fromisoformat(timestamp_str.replace("Z", "+00:00"))
    except Exception:
        dt = datetime.utcnow()

    content_parts = []
    message = str(merged.get("Message", merged.get("Content", ""))).strip()
    if message:
        content_parts.append(message)
    if process_name:
        content_parts.append(f"process={process_name}")
    if username and username != "unknown":
        content_parts.append(f"user={username}")
    if event_id:
        content_parts.append(f"eventid={event_id}")
    content = (" ".join(content_parts) if content_parts else str(merged))[:8000]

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


def normalize_linux_event(event_data: Dict[str, Any]) -> Dict[str, Any]:
    content = str(
        event_data.get("Message", event_data.get("Content", event_data))
    ).strip()[:8000]
    timestamp = _linux_timestamp(content, str(event_data.get("TimeCreated", "")))
    username = str(event_data.get("SubjectUserName", "") or _linux_username(content))
    pid_match = re.search(r"\bpid[=:](\d+)", content, re.IGNORECASE)
    component_match = re.search(r"\btype=([^\s]+)", content, re.IGNORECASE)
    component = str(
        event_data.get(
            "Source",
            component_match.group(1) if component_match else "linux-system",
        )
    )
    template = _infer_template_from_content(content)
    event_codes = {
        "User Added": "E0101",
        "Password Change": "E0201",
        "Privilege Escalation": "E0301",
        "Command Execution": "E0400",
        "Unauthorized Access": "E04625",
        "Successful Login": "E04624",
        "Logoff": "E04634",
        "Group Membership Change": "E04732",
    }

    level = str(event_data.get("Level", "")).upper()
    if not level:
        content_lower = content.lower()
        if any(word in content_lower for word in ("critical", "panic", "fatal")):
            level = "CRITICAL"
        elif any(word in content_lower for word in ("error", "failed", "denied")):
            level = "ERROR"
        elif any(word in content_lower for word in ("warning", "warn")):
            level = "WARNING"
        else:
            level = "INFO"

    return {
        "Month": timestamp.strftime("%b"),
        "Date": str(timestamp.day),
        "Time": timestamp.strftime("%H:%M:%S"),
        "Level": level,
        "Component": component,
        "PID": pid_match.group(1) if pid_match else str(event_data.get("PID", "0")),
        "Content": content,
        "EventId": event_codes.get(template, "E000"),
        "EventTemplate": template,
        "Username": hash_username(username),
        "RawUsername": username,
    }


def normalize_csv_row(row: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    row = {k.strip(): v for k, v in row.items()}

    if str(row.get("Platform", "")).lower() == "linux":
        return normalize_linux_event(row)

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

    has_windows_fields = "EventID" in row or "event_id" in row or "EventId" in row
    if has_windows_fields:
        return normalize_windows_event(row)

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


def _windows_xml_fields(xml_text: str) -> Dict[str, Any]:
    if not xml_text:
        return {}
    try:
        root = ElementTree.fromstring(xml_text)
    except ElementTree.ParseError:
        return {}

    fields: Dict[str, Any] = {}
    for element in root.iter():
        name = element.tag.rsplit("}", 1)[-1]
        if name == "Data":
            key = element.attrib.get("Name")
            if key and element.text is not None:
                fields[key] = element.text
        elif name == "Provider":
            fields.setdefault("ProviderName", element.attrib.get("Name", ""))
        elif name == "TimeCreated":
            fields.setdefault("TimeCreated", element.attrib.get("SystemTime", ""))
        elif name == "Execution":
            fields.setdefault("ExecutionProcessID", element.attrib.get("ProcessID", "0"))
    return fields


def _linux_timestamp(content: str, explicit: str) -> datetime:
    if explicit:
        try:
            return datetime.fromisoformat(explicit.replace("Z", "+00:00"))
        except ValueError:
            pass

    audit_match = re.search(r"audit\((\d+)(?:\.\d+)?:\d+\)", content)
    if audit_match:
        try:
            return datetime.fromtimestamp(int(audit_match.group(1)))
        except (ValueError, OSError):
            pass

    iso_match = re.search(
        r"\b(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})?)",
        content,
    )
    if iso_match:
        try:
            return datetime.fromisoformat(iso_match.group(1).replace("Z", "+00:00"))
        except ValueError:
            pass

    syslog_match = re.match(r"([A-Z][a-z]{2})\s+(\d{1,2})\s+(\d{2}:\d{2}:\d{2})", content)
    if syslog_match:
        try:
            return datetime.strptime(
                f"{datetime.utcnow().year} {' '.join(syslog_match.groups())}",
                "%Y %b %d %H:%M:%S",
            )
        except ValueError:
            pass
    return datetime.utcnow()


def _linux_username(content: str) -> str:
    patterns = (
        r'\bacct="([^"]+)"',
        r"\b(?:user|USER)=([^\s]+)",
        r"\bfor (?:invalid user )?([A-Za-z0-9_.-]+)",
        r"\bsession (?:opened|closed) for user ([A-Za-z0-9_.-]+)",
    )
    for pattern in patterns:
        match = re.search(pattern, content, re.IGNORECASE)
        if match:
            return match.group(1).strip('"')
    return ""


def _infer_template_from_content(content: str) -> str:
    cl = content.lower()
    if "user add" in cl or "useradd" in cl or "adduser" in cl:
        return "User Added"
    if "group" in cl and ("add" in cl or "member" in cl):
        return "Group Membership Change"
    if "password" in cl or "passwd" in cl:
        if "failed" in cl or "invalid" in cl:
            return "Unauthorized Access"
        return "Password Change"
    if "failed" in cl or "denied" in cl or "unauthorized" in cl or "invalid" in cl:
        return "Unauthorized Access"
    if "powershell" in cl or "execve" in cl or "cmd.exe" in cl or "command=" in cl:
        return "Command Execution"
    if (
        "privilege" in cl
        or "sudo" in cl
        or "elevation" in cl
        or "euid=0" in cl
    ):
        return "Privilege Escalation"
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
