FROM python:3.11-slim
WORKDIR /app
RUN apt-get update && apt-get install -y nginx && rm -rf /var/lib/apt/lists/*
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/ ./backend/
COPY frontend/ /var/www/html/
RUN printf 'server {\n  listen 80;\n  root /var/www/html;\n  index index.html;\n  location /api/ { proxy_pass http://127.0.0.1:8000; proxy_set_header Host $host; }\n  location /health { proxy_pass http://127.0.0.1:8000; }\n  location / { try_files $uri $uri/ /index.html; }\n}\n' > /etc/nginx/sites-available/default
RUN printf '#!/bin/bash\nnginx\ncd /app/backend && uvicorn main:app --host 127.0.0.1 --port 8000\n' > /start.sh && chmod +x /start.sh
EXPOSE 80
VOLUME ["/data"]
CMD ["/start.sh"]
