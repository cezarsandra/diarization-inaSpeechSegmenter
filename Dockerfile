FROM nvidia/cuda:12.1.0-cudnn8-runtime-ubuntu22.04

ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update && apt-get install -y --no-install-recommends \
    python3.10 \
    python3-pip \
    ffmpeg \
    && rm -rf /var/lib/apt/lists/*

RUN update-alternatives --install /usr/bin/python python /usr/bin/python3.10 1 \
    && update-alternatives --install /usr/bin/pip pip /usr/bin/pip3 1

WORKDIR /app

RUN pip install --no-cache-dir \
    onnxruntime-gpu \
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
