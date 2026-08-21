"""Sinais do app de pedidos."""

from django.contrib.auth.signals import user_logged_in
from django.dispatch import receiver

from .services import mesclar_carrinho_da_sessao


@receiver(user_logged_in)
def sincronizar_carrinho_ao_logar(sender, request, user, **kwargs):
    """O carrinho montado sem login acompanha o cliente ao entrar na conta."""
    mesclar_carrinho_da_sessao(request, user)
