FROM node:18-alpine AS frontend-build
WORKDIR /app/frontend
COPY frontend/ .
# static only, no build needed

FROM python:3.11-slim
WORKDIR /app

# Install Python deps
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy backend
COPY backend/ ./backend/

# Install nginx for static frontend
RUN apt-get update && apt-get install -y nginx && rm -rf /var/lib/apt/lists/*

# Copy frontend to nginx
COPY frontend/ /var/www/html/

# Nginx config
RUN echo 'server { \
    listen 80; \
    root /var/www/html; \
    index index.html; \
    location /api/ { \
        proxy_pass http://127.0.0.1:8000; \
        proxy_set_header Host $host; \
    } \
    location /health { \
        proxy_pass http://127.0.0.1:8000; \
    } \
    location / { \
        try_files $uri $uri/ /index.html; \
    } \
}' > /etc/nginx/sites-available/default

# Start script
RUN echo '#!/bin/bash\nnginx\ncd /app/backend && uvicorn main:app --host 127.0.0.1 --port 8000' > /start.sh && chmod +x /start.sh

EXPOSE 80
VOLUME ["/data"]
CMD ["/start.sh"]
