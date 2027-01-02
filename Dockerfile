FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PIP_NO_CACHE_DIR=1

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends build-essential libjpeg-dev zlib1g-dev curl ca-certificates ffmpeg && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

RUN mkdir -p /opt/darkmoorai/models \
    && curl --fail --show-error --location --silent --connect-timeout 20 --max-time 180 --retry 3 --retry-delay 2 --retry-all-errors https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task -o /opt/darkmoorai/models/face_landmarker.task \
    && echo '64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff  /opt/darkmoorai/models/face_landmarker.task' | sha256sum -c -

ENV BIOID_LANDMARK_MODEL_PATH=/opt/darkmoorai/models/face_landmarker.task

COPY app ./app
COPY data ./data

ENV PORT=8000
EXPOSE 8000

CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT} --workers 1 --timeout-keep-alive 75"]
