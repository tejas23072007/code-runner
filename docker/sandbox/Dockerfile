FROM python:3.11-slim

WORKDIR /app

RUN adduser --disabled-password --gecos '' runner \
    && chown runner:runner /app

USER runner

CMD ["python"]
