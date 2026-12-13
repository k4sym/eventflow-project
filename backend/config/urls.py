from django.conf import settings
from django.contrib import admin
from django.urls import include, path, re_path
from django.views.static import serve

from events.frontend import index

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/', include('events.urls')),
    # The website's own files. serve() uses safe_join, so "../" cannot leave FRONTEND_DIR.
    # Fine for the course demo (also in Docker); a production setup would hand these to nginx.
    re_path(r'^(?P<path>(?:css|js|img)/.+)$', serve, {'document_root': settings.FRONTEND_DIR}),
    path('', index, name='index'),
]

# JSON errors outside DRF views (ПР 13). They apply when DEBUG=0.
handler400 = 'events.errors.api_bad_request'
handler403 = 'events.errors.api_forbidden'
handler404 = 'events.errors.api_not_found'
handler500 = 'events.errors.api_server_error'
