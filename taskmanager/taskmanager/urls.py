"""Project routes: the admin and the tasks app (ПР 1–2)."""
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('tasks.urls')),
]

# Unknown addresses answer with JSON too (applies when DEBUG=0).
handler404 = 'tasks.views.not_found'
