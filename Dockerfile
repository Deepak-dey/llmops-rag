FROM python:3.12-slim

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app/ app/
COPY prompts/ prompts/
COPY data/docs/ data/docs/
COPY pyproject.toml .

RUN useradd --create-home appuser && chown -R appuser:appuser /app
USER appuser

CMD [ "python", "-m", "app.main", "What is MLflow Tracking?" ]