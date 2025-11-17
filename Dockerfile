FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1

# Install ping and other network tools
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
        build-essential \
        gcc \
        python3-dev \
        libpq-dev \
        iputils-ping \
        net-tools \
        dnsutils \
        curl \
        mtr \
        netcat-traditional \
    && rm -rf /var/lib/apt/lists/*


WORKDIR /app
COPY app/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app/ .
CMD ["python3", "main.py"]


