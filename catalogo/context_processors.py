"""Contexto global de navegação (menu e dados da loja)."""

from django.conf import settings

from .models import Categoria


def navegacao(request):
    return {
        "categorias_menu": Categoria.objects.filter(ativa=True)[:8],
        "loja": settings.LOJA,
    }
