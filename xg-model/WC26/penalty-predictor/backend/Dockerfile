# syntax=docker/dockerfile:1
FROM python:3.11-slim

WORKDIR /app

# System deps (LightGBM needs libgomp)
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/*

# Install Python deps first (layer cache)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy backend source
COPY . .

# Copy model artifacts and data from sibling directories.
# Build context must be set to the project root (see docker-compose below).
# If you're in penalty-predictor-v2/:
#   docker build -f api/Dockerfile .
COPY models/ ./models/
COPY data/penalty_shootouts.csv ./data/penalty_shootouts.csv

ENV PORT=8000

EXPOSE 8000

CMD ["sh", "-c", "uvicorn main:app --host 0.0.0.0 --port ${PORT}"]
