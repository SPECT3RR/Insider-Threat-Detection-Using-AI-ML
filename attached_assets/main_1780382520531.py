#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import subprocess
import os
import sys
import time
from termcolor import cprint, colored
from datetime import datetime

# Initialize colorama on Windows
try:
    import colorama
    colorama.init()
except:
    pass

# ─────────────────────────────
# Utility Functions
# ─────────────────────────────

def print_section(title):
    cprint(f"\n{'=' * 60}", 'cyan')
    cprint(f"🔷 {title}", 'cyan', attrs=['bold'])
    cprint(f"{'=' * 60}\n", 'cyan')

def run_script(path, description):
    print_section(f"▶️ {description}")
    try:
        result = subprocess.run(['python3', path], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        if result.returncode == 0:
            cprint(result.stdout, 'green')
        else:
            cprint("[!] Error occurred:\n", 'red', attrs=['bold'])
            cprint(result.stderr, 'red')
    except Exception as e:
        cprint(f"❌ Failed to run script: {e}", 'red', attrs=['bold'])

def summary():
    print_section("📊 Summary")
    pred_folder = os.path.expanduser("~/user_monitor/predictions")
    if not os.path.exists(pred_folder):
        cprint("Predictions folder not found.", "yellow")
        return

    files = sorted(os.listdir(pred_folder), reverse=True)
    if not files:
        cprint("No prediction results found.", "yellow")
        return

    for file in files[:4]:  # Show recent 4 files only
        file_path = os.path.join(pred_folder, file)
        cprint(f"📁 File: {file}", "blue")
        try:
            with open(file_path, "r") as f:
                lines = f.readlines()
                preview = lines[:3] if len(lines) >= 3 else lines
                for line in preview:
                    cprint("   " + line.strip(), "white")
        except:
            cprint("   Could not read file content.", "red")

# ─────────────────────────────
# Main Flow
# ─────────────────────────────

if __name__ == "__main__":
    print_section("🛡️ Insider Threat Log Monitor — Execution Started")

    # Step 1: Run Log Collector + Encryptor
    run_script("encrypt_and_collect_logs.py", "Collecting & Encrypting Audit Logs")

    # Step 2: Run Decrypt + Prediction
    run_script("decrypt_and_predict.py", "Decrypting Logs & Predicting with ML Model")

    # Step 3: Summary
    summary()

    cprint("\n✅ Process Completed — Logs collected, encrypted, and analyzed.\n", "green", attrs=['bold'])
    cprint("📌 Check 'predictions/' folder for output CSVs (malicious vs normal).", "cyan")
    cprint("📂 Check 'processed/' for archived .bin files.\n", "cyan")
