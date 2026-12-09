"""Main URL routes. Each app keeps its own routes in its own urls.py."""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/auth/", include("accounts.urls")),
    path("api/", include("items.urls")),
    path("api/", include("claims.urls")),
    path("api/", include("audit.views")),
    path("api/", include("accounts.staff")),
]

# While developing (DEBUG=True) Django also serves the uploaded photos.
urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
