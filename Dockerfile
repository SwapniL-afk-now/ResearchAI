# Dockerfile (Final, Version-Matched, Robust CMD)

# --- Stage 1: Build Stage ---
FROM mcr.microsoft.com/playwright/python:v1.41.2-jammy AS builder

WORKDIR /app
COPY requirements.txt .
RUN pip install --default-timeout=1000 --no-cache-dir -r requirements.txt
RUN crawl4ai-setup

# --- Stage 2: Final Production Image ---
FROM python:3.10-bookworm

WORKDIR /app

COPY --from=builder /usr/local/lib/python3.10/dist-packages /usr/local/lib/python3.10/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin

COPY --from=builder /root/.cache /root/.cache
COPY --from=builder /ms-playwright /ms-playwright
ENV PLAYWRIGHT_BROWSERS_PATH=/ms-playwright

COPY . .

EXPOSE 3333

# --- THE FIX IS HERE ---
# Execute uvicorn via the python interpreter to avoid path/shebang issues.
CMD ["python", "-m", "uvicorn", "api:app", "--host", "0.0.0.0", "--port", "3333"]