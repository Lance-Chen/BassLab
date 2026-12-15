FROM python:3.12-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg libsndfile1 && rm -rf /var/lib/apt/lists/*
COPY requirements.txt web.txt ./
RUN --mount=type=secret,id=ca if [ -f /run/secrets/ca ]; then export PIP_CERT=/run/secrets/ca; fi; pip install --no-cache-dir torch==2.6.0 torchaudio==2.6.0 --index-url https://download.pytorch.org/whl/cpu && pip install --no-cache-dir -r web.txt
COPY vendor vendor
COPY *.py index.html ./
ENV TORCH_HOME=/data/models BASSLAB_DATA=/data/library
CMD ["sh","-ec","python prepare.py && exec python -m uvicorn server:app --host 0.0.0.0 --port 8000 --no-access-log"]
