#!/usr/bin/env python3
"""
RunPod serverless handler for INA Speech Segmenter.

Payload schema:
  {
    "input": {
      "gcs_audio_path": "recordings/slujba.mp3",  # path inside GCS_BUCKET (required)
      "gcs_output_prefix": "results/",             # optional, default "results/"
      "energy":       0.01,                        # optional — energy_ratio threshold
      "min_pause":    3.0,                         # optional — seconds gap to merge same-type segments
      "min_duration": 5.0                          # optional — min segment duration to keep
    }
  }

Environment variables:
  GCS_BUCKET                   — GCS bucket name (required)
  GOOGLE_APPLICATION_CREDENTIALS — path to service account key file
  GOOGLE_CREDENTIALS_JSON      — service account key as JSON string (alternative)
  INA_ENERGY                   — default energy_ratio        (default: 0.01)
  INA_MIN_PAUSE                — default min pause to merge  (default: 3.0)
  INA_MIN_DURATION             — default min segment length  (default: 5.0)

Output JSON written to GCS:
  {
    "segments": [
      {"start": "00:00:00:000", "end": "00:01:23:450", "label": "male"},
      {"start": "00:01:23:450", "end": "00:02:10:200", "label": "music"}
    ],
    "params": {"energy": 0.01, "min_pause": 3.0, "min_duration": 5.0},
    "source": "gs://bucket/recordings/slujba.mp3",
    "gcs_json_uri": "gs://bucket/results/slujba.json"
  }
"""

import json
import os
import subprocess
import tempfile
from pathlib import Path

import runpod
from google.cloud import storage
from inaSpeechSegmenter import Segmenter

# ---------------------------------------------------------------------------
# GCS credentials bootstrap (support base64-encoded JSON for RunPod secrets)
# ---------------------------------------------------------------------------

_CREDS_JSON = os.environ.get("GOOGLE_CREDENTIALS_JSON")
if _CREDS_JSON and not os.environ.get("GOOGLE_APPLICATION_CREDENTIALS"):
    import base64
    try:
        decoded = base64.b64decode(_CREDS_JSON).decode("utf-8")
        import json as _json
        _json.loads(decoded)  # validate it's valid JSON
        _CREDS_JSON = decoded
    except Exception:
        pass  # already raw JSON string
    _tmp = tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False)
    _tmp.write(_CREDS_JSON)
    _tmp.close()
    os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = _tmp.name

GCS_BUCKET = os.environ.get("GCS_BUCKET", "")

# Defaults — overridable per-request via payload
_DEFAULT_ENERGY = float(os.environ.get("INA_ENERGY", "0.01"))
_DEFAULT_MIN_PAUSE = float(os.environ.get("INA_MIN_PAUSE", "3.0"))
_DEFAULT_MIN_DURATION = float(os.environ.get("INA_MIN_DURATION", "5.0"))


# ---------------------------------------------------------------------------
# GCS helpers
# ---------------------------------------------------------------------------

def _download(blob_path: str, local_path: str) -> None:
    client = storage.Client()
    client.bucket(GCS_BUCKET).blob(blob_path).download_to_filename(local_path)


def _upload_json(blob_path: str, data: dict) -> str:
    client = storage.Client()
    blob = client.bucket(GCS_BUCKET).blob(blob_path)
    blob.upload_from_string(
        json.dumps(data, indent=2, ensure_ascii=False),
        content_type="application/json",
    )
    return f"gs://{GCS_BUCKET}/{blob_path}"


# ---------------------------------------------------------------------------
# Audio helpers
# ---------------------------------------------------------------------------

def _normalize_audio(input_path: str, output_path: str) -> None:
    cmd = f'ffmpeg -y -i "{input_path}" -af loudnorm "{output_path}" -loglevel error'
    subprocess.run(cmd, shell=True, check=True)


def _format_time(seconds: float) -> str:
    """Returns hh:mm:ss:ms  (e.g. 00:01:23:450)"""
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    ms = int(round((seconds % 1) * 1000))
    return f"{h:02d}:{m:02d}:{s:02d}:{ms:03d}"


# ---------------------------------------------------------------------------
# Segmentation logic (mirrors main.py but returns structured dicts)
# ---------------------------------------------------------------------------

def _merge_and_format(raw_segments: list, min_pause: float, min_duration: float) -> list:
    # Drop silent/no-energy frames
    clean = [s for s in raw_segments if s[0] != "noEnergy"]
    if not clean:
        return []

    merged = []
    curr_l, curr_s, curr_e = clean[0]

    for next_l, next_s, next_e in clean[1:]:
        gap = next_s - curr_e
        same_type_close = next_l == curr_l and gap < min_pause
        next_too_short = (next_e - next_s) < min_duration
        if same_type_close or next_too_short:
            curr_e = next_e
        else:
            merged.append((curr_l, curr_s, curr_e))
            curr_l, curr_s, curr_e = next_l, next_s, next_e

    merged.append((curr_l, curr_s, curr_e))

    return [
        {"start": _format_time(s), "end": _format_time(e), "label": l}
        for l, s, e in merged
    ]


def _run_segmenter(audio_path: str, energy: float, min_pause: float, min_duration: float) -> list:
    seg = Segmenter(energy_ratio=energy)
    raw = seg(audio_path)
    return _merge_and_format(raw, min_pause, min_duration)


# ---------------------------------------------------------------------------
# RunPod handler
# ---------------------------------------------------------------------------

def handler(job):
    inp = job["input"]

    gcs_audio_path: str = inp.get("gcs_audio_path", "")
    if not gcs_audio_path:
        return {"error": "Missing required field: gcs_audio_path"}

    gcs_output_prefix: str = inp.get("gcs_output_prefix", "results/").rstrip("/")
    energy = float(inp.get("energy", _DEFAULT_ENERGY))
    min_pause = float(inp.get("min_pause", _DEFAULT_MIN_PAUSE))
    min_duration = float(inp.get("min_duration", _DEFAULT_MIN_DURATION))

    if not GCS_BUCKET:
        return {"error": "GCS_BUCKET environment variable not set"}

    with tempfile.TemporaryDirectory() as _tmp:
        tmpdir = Path(_tmp)

        # 1 — Download audio from GCS
        audio_filename = Path(gcs_audio_path).name
        local_audio = tmpdir / audio_filename
        print(f"Downloading gs://{GCS_BUCKET}/{gcs_audio_path} ...")
        _download(gcs_audio_path, str(local_audio))

        # 2 — Normalize audio (loudnorm)
        normalized = tmpdir / "normalized.wav"
        print("Normalizing audio...")
        _normalize_audio(str(local_audio), str(normalized))

        # 3 — Run INA segmenter
        print(f"Running INA segmenter (energy={energy}, min_pause={min_pause}, min_duration={min_duration})...")
        segments = _run_segmenter(str(normalized), energy, min_pause, min_duration)

        if not segments:
            return {"error": "No segments detected in audio"}

        # 4 — Build result payload
        result = {
            "segments": segments,
            "params": {
                "energy": energy,
                "min_pause": min_pause,
                "min_duration": min_duration,
            },
            "source": f"gs://{GCS_BUCKET}/{gcs_audio_path}",
        }

        # 5 — Upload JSON to GCS
        stem = Path(gcs_audio_path).stem
        gcs_json_path = f"{gcs_output_prefix}/{stem}.json"
        json_uri = _upload_json(gcs_json_path, result)
        print(f"Uploaded result → {json_uri}")

        result["gcs_json_uri"] = json_uri
        return result


if __name__ == "__main__":
    runpod.serverless.start({"handler": handler})
