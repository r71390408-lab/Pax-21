FROM python:3.11-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg fonts-noto-core fonts-noto-extra fonts-noto-cjk yt-dlp curl ca-certificates gnupg && rm -rf /var/lib/apt/lists/*
# Node 22 is required by the agent-browser npm package.
RUN curl -fsSL https://deb.nodesource.com/setup_22.x | bash - && apt-get install -y nodejs && npm install -g agent-browser && agent-browser install --with-deps && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY server.py studio.py ./
RUN mkdir -p /tmp/hxh_studio
EXPOSE 10000
CMD ["python","server.py"]
