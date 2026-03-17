# INA Speech Segmenter — RunPod Serverless

Detects and timestamps **male**, **female**, **music**, and **noise** segments in an audio file.
Reads input audio from Google Cloud Storage, writes a JSON result back to GCS.

Built on [inaSpeechSegmenter](https://github.com/ina-foss/inaSpeechSegmenter) (v0.8.0), deployed as a [RunPod](https://runpod.io) serverless endpoint.

---

## Output format

```json
{
  "segments": [
    { "start": "00:00:00:000", "end": "00:01:23:450", "label": "male" },
    { "start": "00:01:23:450", "end": "00:02:10:200", "label": "music" },
    { "start": "00:02:10:200", "end": "00:03:05:800", "label": "female" }
  ],
  "params": { "energy": 0.01, "min_pause": 3.0, "min_duration": 5.0 },
  "source": "gs://your-bucket/recordings/audio.mp3",
  "gcs_json_uri": "gs://your-bucket/results/audio.json"
}
```

---

## Parameters

All parameters are optional. Priority order: **request payload → environment variable → default**.

| Parameter | Env var | Default | Description |
|---|---|---|---|
| `energy` | `INA_ENERGY` | `0.01` | Energy ratio threshold — raise to ignore quieter sounds |
| `min_pause` | `INA_MIN_PAUSE` | `3.0` | Max gap (seconds) between same-type segments to merge together |
| `min_duration` | `INA_MIN_DURATION` | `5.0` | Minimum segment duration — shorter segments get merged into the previous one |

---

## Local development

### 1. Prerequisites

- Python 3.10
- `ffmpeg` installed (`sudo apt-get install ffmpeg` or `brew install ffmpeg`)

### 2. Install

```bash
make setup        # installs ffmpeg + Python packages into .venv
# or just Python packages (if ffmpeg already installed):
make install
```

### 3. Run main.py directly (no GCS needed)

`main.py` processes a local file and saves the audio segments to the `segments/` folder.
Edit `INPUT_FILE`, `ENERGY_THR`, `MIN_PAUSE`, `MIN_DURATION` at the top of the file.

```bash
make run
```

---

## Testing the handler locally (exact RunPod simulation)

This runs `handler.py` directly — same code, same flow, same GCS calls as on RunPod.

### 1. Configure credentials

```bash
cp .env.example .env
```

Edit `.env`:

```env
GCS_BUCKET=your-bucket-name
GOOGLE_CREDENTIALS_JSON=<base64-encoded service account JSON>
```

To generate the base64 value:
```bash
# Linux
base64 -w 0 service-account.json

# Mac
base64 -i service-account.json
```

### 2. Configure the test payload

```bash
cp test_input.json.example test_input.json
```

Edit `test_input.json`:

```json
{
  "input": {
    "gcs_audio_path": "recordings/your-audio.mp3",
    "gcs_output_prefix": "results/",
    "energy": 0.01,
    "min_pause": 3.0,
    "min_duration": 5.0
  }
}
```

`gcs_audio_path` is the path inside your bucket (no `gs://bucket/` prefix).
`energy`, `min_pause`, `min_duration` are optional — remove them to use env var defaults.

### 3. Run

```bash
make test
```

The result JSON is printed to the terminal and uploaded to `gs://your-bucket/results/your-audio.json`.

---

## Deploy on RunPod

RunPod builds the Docker image automatically from this GitHub repository.

### 1. Connect the repo

In RunPod → **Serverless** → **New Endpoint** → select **GitHub repo** as the source.
Point it to this repository. RunPod will build the image on every push to `main`.

### 2. Set environment variables (Secrets)

In the endpoint settings → **Environment Variables**:

| Variable | Value |
|---|---|
| `GCS_BUCKET` | your GCS bucket name |
| `GOOGLE_CREDENTIALS_JSON` | base64-encoded service account JSON |
| `INA_ENERGY` | *(optional)* e.g. `0.01` |
| `INA_MIN_PAUSE` | *(optional)* e.g. `3.0` |
| `INA_MIN_DURATION` | *(optional)* e.g. `5.0` |

### 3. Call the endpoint

```bash
curl -X POST https://api.runpod.ai/v2/<endpoint-id>/runsync \
  -H "Authorization: Bearer <RUNPOD_API_KEY>" \
  -H "Content-Type: application/json" \
  -d '{
    "input": {
      "gcs_audio_path": "recordings/audio.mp3",
      "gcs_output_prefix": "results/"
    }
  }'
```

Override parameters per-request as needed:
```json
{
  "input": {
    "gcs_audio_path": "recordings/audio.mp3",
    "energy": 0.005,
    "min_pause": 2.0,
    "min_duration": 3.0
  }
}
```

---

## Project structure

```
handler.py              RunPod serverless handler (entry point for cloud)
main.py                 Local script for quick tests (no GCS)
Dockerfile              Docker image definition (built by RunPod)
requirements.txt        Python dependencies reference
Makefile                Dev shortcuts: setup, run, test, lint, clean
test_handler.py         Local RunPod simulator (called by make test)
.env.example            Template for credentials and defaults
test_input.json.example Template for test payload
```
