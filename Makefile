.PHONY: help venv install test lint clean

VENV   := .venv
PYTHON := $(VENV)/bin/python
PIP    := $(VENV)/bin/pip

help:
	@echo ""
	@echo "INA Speech Segmenter — local dev & test"
	@echo ""
	@echo "Setup:"
	@echo "  make setup              Install system deps (ffmpeg) + Python packages (CPU)"
	@echo "  make setup-gpu          Install system deps (ffmpeg) + Python packages (GPU — onnxruntime-gpu)"
	@echo "  make install            Install Python packages into .venv (CPU)"
	@echo "  make install-gpu        Install Python packages into .venv (GPU — use on CUDA server)"
	@echo ""
	@echo "Run main.py (local, no GCS):"
	@echo "  make run"
	@echo ""
	@echo "Test handler (exact RunPod simulation with real GCS):"
	@echo "  1. cp .env.example .env                            # fill in your credentials"
	@echo "  2. cp test_input.json.example test_input.json      # set gcs_audio_path"
	@echo "  3. make test"
	@echo ""
	@echo "test_input.json options (all optional — fall back to env vars, then defaults):"
	@echo "  energy         float  — energy_ratio threshold     (env: INA_ENERGY,        default: 0.01)"
	@echo "  min_pause      float  — gap in seconds for merge   (env: INA_MIN_PAUSE,     default: 3.0)"
	@echo "  min_duration   float  — minimum segment length     (env: INA_MIN_DURATION,  default: 5.0)"
	@echo ""
	@echo "Other:"
	@echo "  make lint               Check handler.py and main.py syntax"
	@echo "  make clean              Remove output files and temp audio"
	@echo "  make clean-venv         Remove .venv"
	@echo ""

# ----------------------------------------------------------------------------
# Virtual environment
# ----------------------------------------------------------------------------

$(VENV)/bin/activate:
	python3 -m venv $(VENV)
	$(PIP) install --upgrade pip

venv: $(VENV)/bin/activate

# ----------------------------------------------------------------------------
# Install
# ----------------------------------------------------------------------------

install-sys:
	sudo apt-get update && sudo apt-get install -y --no-install-recommends ffmpeg

install: venv
	$(PIP) install --no-cache-dir \
		onnxruntime \
		tensorflow-cpu \
		matplotlib numpy pandas "pyannote.core" Pyro4 pytextgrid scikit-image soundfile
	$(PIP) install --no-cache-dir --no-deps inaSpeechSegmenter==0.8.0
	$(PIP) install --no-cache-dir runpod google-cloud-storage

install-gpu: venv
	$(PIP) install --no-cache-dir \
		onnxruntime-gpu \
		tensorflow-cpu \
		matplotlib numpy pandas "pyannote.core" Pyro4 pytextgrid scikit-image soundfile
	$(PIP) install --no-cache-dir --no-deps inaSpeechSegmenter==0.8.0
	$(PIP) install --no-cache-dir runpod google-cloud-storage

setup: install-sys install
setup-gpu: install-sys install-gpu

# ----------------------------------------------------------------------------
# Run main.py (local test without GCS)
# ----------------------------------------------------------------------------

run: venv
	$(PYTHON) main.py

# ----------------------------------------------------------------------------
# Test handler (simulates RunPod with real GCS)
# ----------------------------------------------------------------------------

test: venv
	@test -f .env || (echo "" && echo "ERROR: .env not found." && echo "       Run: cp .env.example .env  and fill in your credentials." && echo "" && exit 1)
	@test -f test_input.json || (echo "" && echo "ERROR: test_input.json not found." && echo "       Run: cp test_input.json.example test_input.json  and set gcs_audio_path." && echo "" && exit 1)
	$(PYTHON) test_handler.py

# ----------------------------------------------------------------------------
# Maintenance
# ----------------------------------------------------------------------------

lint: venv
	$(PYTHON) -m py_compile handler.py && echo "handler.py: OK"
	$(PYTHON) -m py_compile main.py    && echo "main.py: OK"

clean:
	rm -rf segments normalized.mp3
	@echo "Cleaned."

clean-venv:
	rm -rf $(VENV)
	@echo "Removed .venv"
