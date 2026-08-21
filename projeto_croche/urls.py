"""URLs raiz do projeto."""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

admin.site.site_header = "Ateliê Vity Linhas"
admin.site.site_title = "Vity Linhas — Administração"
admin.site.index_title = "Painel do ateliê"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("conta/", include("contas.urls")),
    path("", include("pedidos.urls")),
    path("", include("personalizacao.urls")),
    path("", include("catalogo.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.BASE_DIR / "static")
