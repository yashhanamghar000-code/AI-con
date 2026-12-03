# AI-CON: Containerized Multi-Agent Admission Intelligence Engine & Neev Web Application

# Stage 1: Build neev-web React + Vite frontend
FROM node:20-alpine AS frontend-builder
WORKDIR /app/neev-web
COPY neev-web/package*.json ./
RUN npm ci
COPY neev-web/ ./
RUN npm run build

# Stage 2: Python FastAPI Backend + Static SPA
FROM python:3.11-slim

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PORT=8000

# Set working directory
WORKDIR /app

# Install system dependencies (curl for healthcheck)
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install PyTorch CPU first to avoid pulling heavy CUDA packages inside container
RUN pip install torch --index-url https://download.pytorch.org/whl/cpu

# Copy and install python dependencies
COPY requirements.txt .
RUN pip install -r requirements.txt

# Copy application backend modules and scripts
COPY scripts/ ./scripts/
COPY neev_backend/ ./neev_backend/
COPY model_artifacts/ ./model_artifacts/
COPY cutoffs/ ./cutoffs/
COPY vector_index/ ./vector_index/
COPY --from=frontend-builder /app/neev-web/dist ./neev-web/dist
COPY interactive_terminal.py extract_data_v4.py build_college_list.py ./

# Expose server port
EXPOSE 8000

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=30s --retries=3 \
  CMD curl -f http://127.0.0.1:8000/api/health || exit 1

# Start FastAPI application
CMD ["python", "scripts/api_server.py", "--host", "0.0.0.0", "--port", "8000"]
