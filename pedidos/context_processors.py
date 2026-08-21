"""Resumo do carrinho disponível em todos os templates (badge do header)."""

from .services import obter_carrinho


def carrinho(request):
    carrinho_atual = obter_carrinho(request, criar=False)
    if carrinho_atual is None:
        return {"carrinho_quantidade": 0, "carrinho_subtotal": 0}
    return {
        "carrinho_quantidade": carrinho_atual.quantidade_total,
        "carrinho_subtotal": carrinho_atual.subtotal,
    }
