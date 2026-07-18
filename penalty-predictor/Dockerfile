FROM python:3.12

WORKDIR /app

# Install Python dependencies
COPY api/requirements.txt ./api/requirements.txt
RUN pip install --no-cache-dir -r api/requirements.txt

# Copy application code and assets
COPY api/           ./api/
COPY models/        ./models/
COPY frontend/dist/ ./frontend/dist/

EXPOSE 7860

WORKDIR /app/api
CMD ["sh", "-c", "python -m uvicorn main:app --host 0.0.0.0 --port ${PORT:-7860}"]
