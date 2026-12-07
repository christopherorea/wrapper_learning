FROM python:3.13-slim

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 HOST=0.0.0.0 PORT=8001 MCP_TRANSPORT=http SKILLS_DIR=/skills
WORKDIR /app

# Solo lo necesario para el MCP, el lector y las skills (sin pytest)
RUN pip install --no-cache-dir "flask>=3.0,<4" "pyyaml>=6.0,<7" "requests>=2.31,<3"

COPY app ./app
COPY exec.py lector.ejemplo.yaml ./

# Las notas y las skills viven FUERA de la imagen: se montan en /data y /skills
VOLUME /data
VOLUME /skills
EXPOSE 8001 8765

# Por defecto: servidor MCP por HTTP (Streamable HTTP en /mcp). Para stdio, pasar --stdio.
ENTRYPOINT ["python", "app/mcp_memoria.py", "--config", "/data/lector.yaml"]
