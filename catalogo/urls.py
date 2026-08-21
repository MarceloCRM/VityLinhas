"""URLs públicas do catálogo."""

from django.urls import path

from . import views

app_name = "catalogo"

urlpatterns = [
    path("", views.home, name="home"),
    path("loja/", views.CatalogoView.as_view(), name="lista"),
    path("busca/autocomplete/", views.busca_autocomplete, name="autocomplete"),
    path("categoria/<slug:slug>/", views.CatalogoView.as_view(), name="categoria"),
    path("produto/<slug:slug>/", views.ProdutoDetailView.as_view(), name="produto"),
    path("produto/<slug:slug>/favoritar/", views.alternar_favorito, name="favoritar"),
    path("produto/<slug:slug>/avaliar/", views.avaliar, name="avaliar"),
    path("sobre/", views.sobre, name="sobre"),
    path("contato/", views.contato, name="contato"),
    path("politicas/<str:tipo>/", views.pagina_legal, name="legal"),
]
