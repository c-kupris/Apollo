FROM python:3.11-slim

# ---- Environment ----
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# ---- System Dependencies ----
# ---- System Dependencies ----
RUN apt-get update && apt-get install -y --no-install-recommends \
    # OpenCV / EasyOCR / Graphics / ML
    libgl1 \
    libglib2.0-0 \
    libsm6 \
    libxext6 \
    libxrender1 \
    libgomp1 \
    # WeasyPrint dependencies
    libpango-1.0-0 \
    libpangoft2-1.0-0 \
    libpangocairo-1.0-0 \
    libgdk-pixbuf-2.0-0 \
    libharfbuzz0b \
    shared-mime-info \
    # Fonts
    fonts-liberation \
    # Build tools
    gcc \
    python3-dev \
    libffi-dev \
    make \
    && ldconfig \
    && rm -rf /var/lib/apt/lists/*

# ---- Python Dependencies ----
COPY requirements.txt .
RUN pip install --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# ---- Application Code ----
COPY . .

EXPOSE 8080

CMD ["sh", "-c", "gunicorn -w 1 --threads 8 --timeout 120 --bind 0.0.0.0:${PORT} app:app"]