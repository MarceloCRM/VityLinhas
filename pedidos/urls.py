"""URLs de carrinho, checkout e pedidos."""

from django.urls import path

from . import views

app_name = "pedidos"

urlpatterns = [
    path("carrinho/", views.ver_carrinho, name="carrinho"),
    path(
        "carrinho/adicionar/<slug:slug>/",
        views.adicionar_ao_carrinho,
        name="adicionar",
    ),
    path("carrinho/item/<int:pk>/atualizar/", views.atualizar_item, name="atualizar_item"),
    path("carrinho/item/<int:pk>/remover/", views.remover_item, name="remover_item"),
    path("carrinho/cupom/aplicar/", views.aplicar_cupom, name="aplicar_cupom"),
    path("carrinho/cupom/remover/", views.remover_cupom, name="remover_cupom"),
    path("carrinho/frete/", views.calcular_frete, name="calcular_frete"),
    path("checkout/", views.checkout, name="checkout"),
    path("pedido/<str:numero>/confirmado/", views.pedido_confirmado, name="confirmado"),
    path("pedido/<str:numero>/", views.detalhe_pedido, name="detalhe"),
    path("meus-pedidos/", views.meus_pedidos, name="meus_pedidos"),
]
