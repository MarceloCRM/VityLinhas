"""URLs da personalização."""

from django.urls import path

from . import views

app_name = "personalizacao"

urlpatterns = [
    path("personalizar/<slug:slug>/calcular/", views.recalcular, name="recalcular"),
    path("personalizar/<slug:slug>/salvar/", views.salvar, name="salvar"),
    path("minhas-personalizacoes/", views.minhas_personalizacoes, name="minhas"),
    path("minhas-personalizacoes/<int:pk>/excluir/", views.excluir, name="excluir"),
    path("p/<str:codigo>/", views.compartilhada, name="compartilhada"),
]
