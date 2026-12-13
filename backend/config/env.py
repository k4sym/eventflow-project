"""Reading settings from environment variables (ПР 14). Pure functions, so they are easy to test."""
from urllib.parse import unquote, urlparse

from django.core.exceptions import ImproperlyConfigured

TRUE = {'1', 'true', 'yes', 'on'}
FALSE = {'0', 'false', 'no', 'off', ''}


def env_bool(env, name, default):
    raw = env.get(name)
    if raw is None:
        return default
    value = raw.strip().lower()
    if value in TRUE:
        return True
    if value in FALSE:
        return False
    raise ImproperlyConfigured(f'{name} must be 1/0, true/false, yes/no or on/off, got {raw!r}')


def env_int(env, name, default):
    raw = (env.get(name) or '').strip()
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError:
        raise ImproperlyConfigured(f'{name} must be a whole number, got {raw!r}') from None


def env_list(env, name, default=''):
    return [item.strip() for item in env.get(name, default).split(',') if item.strip()]


def _postgres(name, user='', password='', host='', port=''):
    if not name:
        raise ImproperlyConfigured('DB_NAME (or the database in DATABASE_URL) is required for PostgreSQL')
    return {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': name, 'USER': user, 'PASSWORD': password, 'HOST': host, 'PORT': str(port or ''),
        'CONN_MAX_AGE': 60,
        'CONN_HEALTH_CHECKS': True,
    }


def database_config(env, base_dir):
    """SQLite by default; PostgreSQL from DATABASE_URL or DB_ENGINE=postgresql + DB_NAME/DB_USER/..."""
    url = env.get('DATABASE_URL', '').strip()
    if url:
        parsed = urlparse(url)
        if parsed.scheme in ('postgres', 'postgresql'):
            return _postgres(
                unquote(parsed.path.lstrip('/')), unquote(parsed.username or ''), unquote(parsed.password or ''),
                parsed.hostname or '', parsed.port or '',
            )
        if parsed.scheme == 'sqlite':
            # sqlite:///db.sqlite3 is relative, sqlite:////data/db.sqlite3 absolute: drop exactly one slash.
            path = parsed.path[1:] if parsed.path.startswith('/') else parsed.path
            return _sqlite(unquote(path) or base_dir / 'db.sqlite3')
        raise ImproperlyConfigured(f'Unsupported DATABASE_URL scheme: {parsed.scheme!r}')

    engine = env.get('DB_ENGINE', 'sqlite').strip().lower()
    if engine in ('postgres', 'postgresql'):
        return _postgres(env.get('DB_NAME', ''), env.get('DB_USER', ''), env.get('DB_PASSWORD', ''),
                         env.get('DB_HOST', 'localhost'), env.get('DB_PORT', '5432'))
    if engine == 'sqlite':
        return _sqlite(env.get('SQLITE_PATH') or base_dir / 'db.sqlite3')
    raise ImproperlyConfigured(f'Unknown DB_ENGINE: {engine!r} (use sqlite or postgresql)')


def _sqlite(name):
    return {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': name,
        # IMMEDIATE takes the write lock at BEGIN, so concurrent purchases queue instead of failing
        # with "database is locked". These options exist only for SQLite.
        'OPTIONS': {'transaction_mode': 'IMMEDIATE', 'timeout': 20},
    }
