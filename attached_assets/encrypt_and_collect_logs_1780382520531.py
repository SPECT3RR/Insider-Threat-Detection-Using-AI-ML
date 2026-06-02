#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import os, glob, csv, re, pickle
from datetime import datetime
from Crypto.Cipher import AES
from Crypto.Util.Padding import pad
import uuid

from io import StringIO

# ─────────────────────────────────────────────
# 1. Paths & Setup
# ─────────────────────────────────────────────
BASE_DIR     = os.path.expanduser("~/user_monitor")
AUDIT_LOG    = "/var/log/audit/audit.log"
KEY_PATH     = os.path.join(BASE_DIR, "aes_key.bin")
RAW_FOLDER   = os.path.join(BASE_DIR, "raw")
ENC_FOLDER   = os.path.join(BASE_DIR, "encrypted")

os.makedirs(RAW_FOLDER, exist_ok=True)
os.makedirs(ENC_FOLDER, exist_ok=True)

# ─────────────────────────────────────────────
# 2. Load AES Encryption Key
# ─────────────────────────────────────────────
print("[*] Loading AES key …")
key = open(KEY_PATH, "rb").read()

# ─────────────────────────────────────────────
# 3. Event Rule Mapping (Basic tags for demo)
# ─────────────────────────────────────────────
def event_rules(content):
    content_lower = content.lower()
    if "user" in content_lower and "add" in content_lower:
        return "E101", "User Added"
    elif "passwd" in content_lower and "change" in content_lower:
        return "E201", "Password Change"
    elif "sudo" in content_lower or "root" in content_lower:
        return "E301", "Privilege Escalation"
    elif "execve" in content_lower or "command" in content_lower:
        return "E400", "Command Execution"
    else:
        return "E000", "Uncategorized"

# ─────────────────────────────────────────────
# 4. Parse Each Log Line
# ─────────────────────────────────────────────
def parse_audit_line(line, lid):
    pattern = re.compile(r"audit\((\d+)\.\d+:\d+\)")
    match = pattern.search(line)

    if match:
        timestamp = datetime.fromtimestamp(int(match.group(1)))
        month     = timestamp.strftime("%b")
        date      = timestamp.strftime("%d")
        time      = timestamp.strftime("%H:%M:%S")
    else:
        month = date = time = ""

    # Extract possible metadata
    if "type=" in line:
        component = re.search(r"type=([^\s]+)", line)
        component = component.group(1) if component else "unknown"
    else:
        component = "unknown"

    if "pid=" in line:
        pid = re.search(r"pid=(\d+)", line)
        pid = pid.group(1) if pid else "0"
    else:
        pid = "0"

    level = "INFO"
    content = line.strip()

    event_id, event_template = event_rules(content)

    return [lid, month, date, time, level, component, pid, content, event_id, event_template]

# ─────────────────────────────────────────────
# 5. Read and Process All Logs
# ─────────────────────────────────────────────
print("[*] Reading audit logs …")
with open(AUDIT_LOG, "r", errors="ignore") as f:
    lines = f.readlines()

if not lines:
    print("[-] No logs found in audit.log. Exiting.")
    exit(0)

structured = []
for lid, line in enumerate(lines, start=1):
    row = parse_audit_line(line, lid)
    structured.append(row)

# ─────────────────────────────────────────────
# 6. Save as CSV (Raw Structured File)
# ─────────────────────────────────────────────
timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
csv_name  = f"audit_structured_{timestamp}.csv"
csv_path  = os.path.join(RAW_FOLDER, csv_name)

with open(csv_path, "w", newline="", encoding="utf-8") as f:
    writer = csv.writer(f)
    writer.writerow(["LineId", "Month", "Date", "Time", "Level", "Component", "PID", "Content", "EventId", "EventTemplate"])
    writer.writerows(structured)

print(f"[+] Structured logs saved: {csv_path}")

# ─────────────────────────────────────────────
# 7. Encrypt the CSV file
# ─────────────────────────────────────────────
with open(csv_path, "rb") as f:
    plaintext = f.read()

iv = os.urandom(16)
cipher = AES.new(key, AES.MODE_CBC, iv)
ciphertext = cipher.encrypt(pad(plaintext, AES.block_size))

enc_path = os.path.join(ENC_FOLDER, f"enc_logs_{timestamp}.bin")
with open(enc_path, "wb") as f:
    f.write(iv + ciphertext)

print(f"[✔] Encrypted log saved: {enc_path}")
