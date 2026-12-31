FROM python:3.12-slim

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app/ app/
COPY prompts/ prompts/
COPY data/docs/ data/docs/
COPY project.toml .

RUN useradd --create-home appouser && chown -R appouser:appouser /app
USER appouser

CMD [ "python", "-m", "app.main", "What is MLflow Tracking?" ]