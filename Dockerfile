# Multi-stage Dockerfile for Production Deployment
# ----------------------------------------------------
# Stage 1: Frontend Build
FROM node:20-alpine AS frontend-builder
WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm ci --silent
COPY frontend/ ./
RUN npm run build

# Stage 2: Backend & Production Runtime
FROM python:3.11-slim AS runner
WORKDIR /app/backend

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Copy backend requirements and install
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

# Copy backend code
COPY backend/ ./

# Copy built frontend static files
COPY --from=frontend-builder /app/frontend/dist /app/backend/static

EXPOSE 8000
ENV PORT=8000
ENV HOST=0.0.0.0

CMD ["uvicorn", "server:app", "--host", "0.0.0.0", "--port", "8000"]
