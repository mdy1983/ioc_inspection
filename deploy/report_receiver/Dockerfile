FROM python:3.11-slim-bookworm

WORKDIR /app/report_receiver

COPY report_receiver/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY report_common /app/report_common
COPY report_receiver /app/report_receiver

ENV HOST=0.0.0.0
ENV PORT=5002
ENV PYTHONUNBUFFERED=1

RUN mkdir -p /app/report_receiver/storage/reports

EXPOSE 5002

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:5002/health', timeout=3)" || exit 1

WORKDIR /app/report_receiver
CMD ["python", "receiver_app.py"]
