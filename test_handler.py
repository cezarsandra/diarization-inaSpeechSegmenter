#!/usr/bin/env python3
"""
Local test runner for handler.py.
Simulates exactly how RunPod calls the handler:
  - loads env vars from .env
  - reads the payload from test_input.json
  - calls handler(job) directly
  - prints the formatted response

Usage:
  make test
  # or directly:
  python test_handler.py
"""

import json
import os
import sys
from pathlib import Path

# ---------------------------------------------------------------------------
# 1. Load .env
# ---------------------------------------------------------------------------

env_file = Path(__file__).parent / ".env"
if not env_file.exists():
    print("ERROR: .env not found. Run: cp .env.example .env")
    sys.exit(1)

print("--- Loading .env ---")
for line in env_file.read_text().splitlines():
    line = line.strip()
    if not line or line.startswith("#"):
        continue
    if "=" not in line:
        continue
    key, _, value = line.partition("=")
    key = key.strip()
    value = value.strip().strip('"').strip("'")
    os.environ.setdefault(key, value)
    # Mask sensitive values
    display = value[:6] + "..." if len(value) > 10 and ("KEY" in key or "JSON" in key or "CRED" in key) else value
    print(f"  {key} = {display}")

# ---------------------------------------------------------------------------
# 2. Load test_input.json
# ---------------------------------------------------------------------------

input_file = Path(__file__).parent / "test_input.json"
if not input_file.exists():
    print("\nERROR: test_input.json not found. Run: cp test_input.json.example test_input.json")
    sys.exit(1)

payload = json.loads(input_file.read_text())
print(f"\n--- Payload ---")
print(json.dumps(payload, indent=2, ensure_ascii=False))

# ---------------------------------------------------------------------------
# 3. Call handler
# ---------------------------------------------------------------------------

print("\n--- Running handler ---\n")
from handler import handler  # noqa: E402 — import after env vars are set

result = handler(payload)

# ---------------------------------------------------------------------------
# 4. Print result
# ---------------------------------------------------------------------------

print("\n--- Result ---\n")
print(json.dumps(result, indent=2, ensure_ascii=False))

if "error" in result:
    print(f"\nSTATUS: ERROR — {result['error']}")
    sys.exit(1)
else:
    segments = result.get("segments", [])
    print(f"\nSTATUS: OK — {len(segments)} segments detected")
    print(f"JSON saved to GCS: {result.get('gcs_json_uri', 'N/A')}")
