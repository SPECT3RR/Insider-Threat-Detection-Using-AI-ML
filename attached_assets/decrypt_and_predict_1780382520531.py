#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import os, glob, pickle
import pandas as pd
import numpy as np
from datetime import datetime
from Crypto.Cipher import AES
from Crypto.Util.Padding import unpad
from io import StringIO
import xgboost as xgb

# ─────────────────────────────
# 1. Paths & Setup
# ─────────────────────────────
BASE_DIR       = os.path.expanduser("~/user_monitor")
KEY_PATH       = os.path.join(BASE_DIR, "aes_key.bin")
ENC_FOLDER     = os.path.join(BASE_DIR, "encrypted")
PROC_FOLDER    = os.path.join(BASE_DIR, "processed")
PRED_FOLDER    = os.path.join(BASE_DIR, "predictions")
MODEL_PATH     = os.path.join(BASE_DIR, "xgboost_model.pkl")
ENCODER_PATH   = os.path.join(BASE_DIR, "tfidf_vectorizer.pkl")

os.makedirs(PROC_FOLDER, exist_ok=True)
os.makedirs(PRED_FOLDER, exist_ok=True)

print("[*] Loading model and encoders …")

# ─────────────────────────────
# 2. Load Model and Preprocessing Tools
# ─────────────────────────────
with open(MODEL_PATH, "rb") as f:
    model = pickle.load(f)

with open(ENCODER_PATH, "rb") as f:
    vectorizer_data = pickle.load(f)
    vectorizer = vectorizer_data["vectorizer"]
    encoders = vectorizer_data["encoders"]

key = open(KEY_PATH, "rb").read()

# ─────────────────────────────
# 3. Decrypt and Predict
# ─────────────────────────────
encrypted_files = sorted(glob.glob(os.path.join(ENC_FOLDER, "*.bin")))
if not encrypted_files:
    print("[-] No encrypted files found. Exiting.")
    exit(0)

for enc_path in encrypted_files:
    fname = os.path.basename(enc_path)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    print(f"[+] Decrypting {fname} …")

    # 3a. Decrypt AES
    try:
        data = open(enc_path, "rb").read()
        iv, ct = data[:16], data[16:]
        cipher = AES.new(key, AES.MODE_CBC, iv)
        plaintext = unpad(cipher.decrypt(ct), AES.block_size).decode(errors="ignore")
    except Exception as e:
        print(f"[!] Error decrypting {fname}: {e}")
        os.rename(enc_path, os.path.join(PROC_FOLDER, fname))
        continue

    # 3b. Load and check CSV
    df_raw = pd.read_csv(StringIO(plaintext))
    df_raw.columns = [col.strip() for col in df_raw.columns]

    if df_raw.empty:
        print(f"    [!] Skipping {fname} — decrypted file is empty.")
        os.rename(enc_path, os.path.join(PROC_FOLDER, fname))
        continue

    # 3c. Preprocessing
    try:
        df_raw['Month'] = encoders['month'].transform(df_raw['Month'])
        df_raw['Level'] = encoders['level'].transform(df_raw['Level'])
        df_raw['Component'] = encoders['component'].transform(df_raw['Component'])
        df_raw['EventTemplate'] = encoders['event_template'].transform(df_raw['EventTemplate'])
    except Exception as e:
        print(f"    [!] Skipping {fname} — encoding error: {e}")
        os.rename(enc_path, os.path.join(PROC_FOLDER, fname))
        continue

    # 3d. TF-IDF Vectorize Content
    try:
        content_features = vectorizer.transform(df_raw['Content']).toarray()
    except Exception as e:
        print(f"    [!] Skipping {fname} — TF-IDF error: {e}")
        os.rename(enc_path, os.path.join(PROC_FOLDER, fname))
        continue

    # 3e. Final Feature Set
    base_features = df_raw[['Month', 'Date', 'Level', 'Component', 'PID', 'EventTemplate']].values
    features = np.hstack((base_features, content_features))

    # 3f. Prediction
    predictions = model.predict(features)
    df_raw["prediction"] = predictions

    # 3g. Save results
    mal_df = df_raw[df_raw["prediction"] == 1]
    norm_df = df_raw[df_raw["prediction"] == 0]

    mal_path = os.path.join(PRED_FOLDER, f"malicious_{stamp}.csv")
    norm_path = os.path.join(PRED_FOLDER, f"normal_{stamp}.csv")

    mal_df.to_csv(mal_path, index=False)
    norm_df.to_csv(norm_path, index=False)

    print(f"    ↳ Malicious: {len(mal_df)} | Normal: {len(norm_df)}")
    print(f"    ↳ Saved to {mal_path} & {norm_path}")

    # 3h. Move processed file
    os.rename(enc_path, os.path.join(PROC_FOLDER, fname))
    print(f"    ↳ Archived {fname} to processed/\n")

print("[✔] All encrypted files processed.")
