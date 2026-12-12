FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
RUN useradd --uid 10001 --create-home appuser
COPY requirements.txt requirements.lock pyproject.toml ./
RUN pip install --no-cache-dir --retries 10 --timeout 180 -r requirements.lock
COPY --chown=10001:10001 . .
USER 10001:10001
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
