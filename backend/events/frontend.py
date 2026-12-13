from django.conf import settings
from django.http import FileResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import ensure_csrf_cookie


@never_cache
@ensure_csrf_cookie
def index(request):
    """The SPA shell. Routing is hash-based, so this one URL serves every page."""
    return FileResponse(open(settings.FRONTEND_DIR / 'index.html', 'rb'), content_type='text/html; charset=utf-8')
