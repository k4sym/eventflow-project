# EventFlow: Django API + the website's static files in one image (ПР 15).
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app
COPY backend/requirements.txt backend/requirements.txt
RUN pip install -r backend/requirements.txt

COPY backend backend
COPY eventflow eventflow

# The key below exists only for collectstatic during the build; the running container gets its own from .env.
RUN sed -i 's/\r$//' backend/entrypoint.sh \
 && chmod +x backend/entrypoint.sh \
 && DJANGO_SECRET_KEY=build-only-not-a-secret DJANGO_DEBUG=0 python backend/manage.py collectstatic --noinput \
 && useradd --create-home --uid 1000 app \
 && chown -R app /app/backend

USER app
WORKDIR /app/backend
EXPOSE 8000
# The check sends the first allowed host as Host, so it passes whatever DJANGO_ALLOWED_HOSTS says.
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s \
  CMD python -c "import os, urllib.request as u; h = os.environ.get('DJANGO_ALLOWED_HOSTS', 'localhost').split(',')[0].strip().lstrip('.'); h = 'localhost' if h in ('', '*') else h; u.urlopen(u.Request('http://127.0.0.1:8000/api/categories/', headers={'Host': h}), timeout=4)"
ENTRYPOINT ["./entrypoint.sh"]
