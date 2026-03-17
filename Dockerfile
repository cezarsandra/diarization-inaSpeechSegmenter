FROM python:3.10-slim

# System deps: ffmpeg for audio processing
RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install Python deps
# Order matters: onnxruntime (CPU) must be installed before inaSpeechSegmenter
# so pip doesn't pull in onnxruntime-gpu
RUN pip install --no-cache-dir \
    onnxruntime \
    tensorflow-cpu \
    matplotlib \
    numpy \
    pandas \
    "pyannote.core" \
    Pyro4 \
    pytextgrid \
    scikit-image \
    soundfile

RUN pip install --no-cache-dir --no-deps inaSpeechSegmenter==0.8.0

RUN pip install --no-cache-dir \
    runpod \
    google-cloud-storage

# Pre-download INA models at build time so the first request isn't slow
RUN python -c "from inaSpeechSegmenter import Segmenter; Segmenter()"

COPY handler.py .

CMD ["python", "-u", "handler.py"]
