import os
import re
import json
import glob
import anthropic
import pandas as pd
from flask import Flask, request, jsonify, render_template
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))


def extract_json(text):
    """Extract the first valid JSON object from a string, however Claude wrapped it."""
    text = text.strip()
    text = re.sub(r'^```[a-zA-Z]*\n?', '', text)
    text = re.sub(r'\n?```$', '', text.strip())
    text = text.strip()
    start = text.find('{')
    if start == -1:
        raise ValueError("No JSON object found in response")
    depth, end = 0, -1
    for i, ch in enumerate(text[start:], start):
        if ch == '{': depth += 1
        elif ch == '}':
            depth -= 1
            if depth == 0:
                end = i
                break
    if end == -1:
        raise ValueError(f"Unmatched braces — response was likely truncated. Raw tail: ...{text[-200:]!r}")
    return json.loads(text[start:end+1])


def summarise_df(df, max_total=600):
    """Send a smart data summary. Sends full data if small; for grouped data sends every Nth row per group."""
    lines = []
    lines.append(f"Columns: {list(df.columns)}")
    lines.append(f"Total rows: {df.shape[0]}")
    for col in df.columns:
        if df[col].dtype == object:
            uniq = sorted(df[col].dropna().unique().tolist())
            lines.append(f"  {col}: {df[col].nunique()} unique values — {uniq[:30]}")
        else:
            lines.append(f"  {col}: min={df[col].min()}, max={df[col].max()}, mean={df[col].mean():.2f}")

    # send everything if small enough
    if df.shape[0] <= max_total:
        lines.append(f"\nFull data ({df.shape[0]} rows):")
        lines.append(df.to_string(index=False))
        return "\n".join(lines)

    # detect a grouping column
    group_col = next(
        (c for c in df.columns if df[c].dtype == object and 2 <= df[c].nunique() <= 20),
        None
    )
    if group_col:
        groups = df[group_col].unique()
        rows_per_group = max(20, max_total // len(groups))
        # evenly sample each group to preserve shape
        sampled = pd.concat([
            df[df[group_col] == g].iloc[::max(1, len(df[df[group_col] == g]) // rows_per_group)]
            for g in groups
        ])
        lines.append(f"\nData evenly sampled by '{group_col}' (~{rows_per_group} rows/group, {len(sampled)} total):")
        lines.append(sampled.to_string(index=False))
    else:
        step = max(1, df.shape[0] // max_total)
        sampled = df.iloc[::step]
        lines.append(f"\nData evenly sampled (every {step} rows, {len(sampled)} total):")
        lines.append(sampled.to_string(index=False))

    return "\n".join(lines)


app = Flask(__name__)

from house_style import SYSTEM_PROMPT

client = anthropic.Anthropic(api_key=os.environ.get("ANTHROPIC_API_KEY"))


# ── routes ────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/browse")
def browse_folder():
    import subprocess, sys, threading, time
    script = (
        "import tkinter as tk; from tkinter import filedialog; "
        "root = tk.Tk(); root.withdraw(); root.wm_attributes('-topmost', True); "
        "f = filedialog.askdirectory(title='Select data folder'); "
        "root.destroy(); print(f or '')"
    )
    proc = subprocess.Popen([sys.executable, '-c', script],
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    def _activate():
        time.sleep(0.6)
        subprocess.run(
            ['osascript', '-e',
             f'tell application "System Events" to set frontmost of (first process whose unix id is {proc.pid}) to true'],
            capture_output=True)
    threading.Thread(target=_activate, daemon=True).start()
    try:
        stdout, _ = proc.communicate(timeout=120)
        folder = stdout.strip()
        return jsonify({"folder": folder if folder else None})
    except subprocess.TimeoutExpired:
        proc.kill()
        return jsonify({"folder": None})


@app.route("/api/ls")
def list_dir():
    path = os.path.expanduser(request.args.get("path", "~"))
    if not os.path.isdir(path):
        return jsonify({"error": "Not a directory"}), 400
    try:
        entries = sorted(os.listdir(path))
        dirs = [e for e in entries if os.path.isdir(os.path.join(path, e)) and not e.startswith('.')]
        parent = os.path.dirname(path) if path != '/' else None
        return jsonify({"path": path, "dirs": dirs, "parent": parent})
    except PermissionError:
        return jsonify({"error": "Permission denied"}), 403


@app.route("/api/files")
def list_files():
    folder = request.args.get("folder", os.path.expanduser("~/Projects/research-engine/data"))
    folder = os.path.expanduser(folder)
    if not os.path.isdir(folder):
        return jsonify({"error": f"Not a directory: {folder}"}), 400
    files = sorted(glob.glob(os.path.join(folder, "*.csv")) +
                   glob.glob(os.path.join(folder, "*.tsv")) +
                   glob.glob(os.path.join(folder, "*.json")))
    return jsonify({"files": [os.path.basename(f) for f in files], "folder": folder})


@app.route("/api/preview")
def preview_file():
    folder = request.args.get("folder", os.path.expanduser("~/Projects/research-engine/data"))
    folder = os.path.expanduser(folder)
    filename = request.args.get("file", "")
    path = os.path.join(folder, filename)
    if not os.path.exists(path):
        return jsonify({"error": "File not found"}), 404
    try:
        df = pd.read_csv(path)
        return jsonify({
            "columns": list(df.columns),
            "rows":    df.shape[0],
            "preview": df.head(5).to_dict(orient="records"),
            "dtypes":  {col: str(dtype) for col, dtype in df.dtypes.items()},
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 400


@app.route("/api/generate", methods=["POST"])
def generate():
    body        = request.json or {}
    description = body.get("description", "")
    folder      = os.path.expanduser(body.get("folder", "~/Projects/research-engine/data"))
    filename    = body.get("file", "")
    inline_data = body.get("inline_data", "")

    data_context = ""
    if filename:
        path = os.path.join(folder, filename)
        if os.path.exists(path):
            try:
                df = pd.read_csv(path)
                data_context = f"\nDATA FILE: {filename}\n{summarise_df(df)}\n"
            except Exception as e:
                data_context = f"\nCould not read file: {e}\n"
    elif inline_data:
        data_context = f"\nINLINE DATA:\n{inline_data}\n"

    user_message = f"{data_context}\nCHART REQUEST: {description}"

    raw = ""
    try:
        response = client.messages.create(
            model="claude-sonnet-4-6",
            max_tokens=8000,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": user_message}],
        )
        raw = response.content[0].text.strip()
        print(f"[generate] stop_reason={response.stop_reason}, chars={len(raw)}")
        if response.stop_reason == "max_tokens":
            print("[generate] WARNING: response was truncated!")
        spec = extract_json(raw)
        return jsonify({"spec": spec})
    except (ValueError, json.JSONDecodeError) as e:
        print(f"[generate] parse error: {e}\nRAW TAIL: {raw[-500:]}")
        return jsonify({"error": f"Could not parse chart spec: {e}"}), 500
    except Exception as e:
        print(f"[generate] error: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/api/modify", methods=["POST"])
def modify():
    body        = request.json or {}
    instruction = body.get("instruction", "")
    spec        = body.get("spec", {})

    user_message = f"""Here is the current Plotly chart spec:
{json.dumps(spec, indent=2)}

MODIFICATION REQUEST: {instruction}

Return the complete updated Plotly spec as JSON. Same format — just "data" and "layout" keys. No markdown, no explanation."""

    raw = ""
    try:
        response = client.messages.create(
            model="claude-sonnet-4-6",
            max_tokens=8000,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": user_message}],
        )
        raw = response.content[0].text.strip()
        print(f"[modify] stop_reason={response.stop_reason}, chars={len(raw)}")
        if response.stop_reason == "max_tokens":
            print("[modify] WARNING: response was truncated!")
        new_spec = extract_json(raw)
        return jsonify({"spec": new_spec})
    except (ValueError, json.JSONDecodeError) as e:
        print(f"[modify] parse error: {e}\nRAW TAIL: {raw[-500:]}")
        return jsonify({"error": f"Could not parse chart spec: {e}"}), 500
    except Exception as e:
        print(f"[modify] error: {e}")
        return jsonify({"error": str(e)}), 500


if __name__ == "__main__":
    print("Chart engine running → http://localhost:5001")
    app.run(debug=True, port=5001)
