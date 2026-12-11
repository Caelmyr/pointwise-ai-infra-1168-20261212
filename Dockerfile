FROM python:3.11-slim
WORKDIR /app
ENV PYTHONPATH=/app/src PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY src /app/src
COPY fixtures /app/fixtures
RUN mkdir /data
EXPOSE 8080
ENTRYPOINT ["python", "-m", "glazeaudit", "--state", "/data/tray.json"]
CMD ["serve", "--host", "0.0.0.0", "--port", "8080"]
