"""Carrinho, checkout e acompanhamento de pedidos."""

import json
from decimal import Decimal

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.mail import send_mail
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.views.decorators.http import require_POST

from catalogo.models import Produto
from personalizacao.services import formatar_moeda

from .forms import CheckoutForm, CupomForm
from .models import Carrinho, CarrinhoItem, Cupom, Pedido
from .services import (
    CHAVE_CUPOM_SESSAO,
    adicionar_item,
    calcular_totais,
    cupom_da_sessao,
    fechar_pedido,
    obter_carrinho,
    revalidar_carrinho,
)


# ---------------------------------------------------------------------------
# Carrinho
# ---------------------------------------------------------------------------
def ver_carrinho(request):
    carrinho = obter_carrinho(request)
    avisos = revalidar_carrinho(carrinho)
    for aviso in avisos:
        messages.warning(request, aviso)

    cupom = cupom_da_sessao(request, carrinho.subtotal)
    contexto = {
        "carrinho": carrinho,
        "itens": carrinho.itens.select_related("produto"),
        "totais": calcular_totais(carrinho, cupom),
        "form_cupom": CupomForm(),
    }
    return render(request, "pedidos/carrinho.html", contexto)


@require_POST
def adicionar_ao_carrinho(request, slug):
    """
    Recebe a personalização montada no visualizador 3D.

    O preço enviado pelo navegador é ignorado: tudo é recalculado no servidor.
    """
    produto = get_object_or_404(Produto, slug=slug, ativo=True)
    carrinho = obter_carrinho(request)

    configuracao, quantidade = _ler_configuracao(request)
    item, resultado = adicionar_item(carrinho, produto, configuracao, quantidade)

    if not resultado.valido:
        if _e_ajax(request):
            return JsonResponse(
                {"ok": False, "erros": resultado.erros}, status=400
            )
        for erro in resultado.erros:
            messages.error(request, erro)
        return redirect(produto.get_absolute_url())

    if _e_ajax(request):
        return JsonResponse(
            {
                "ok": True,
                "mensagem": f"{produto.nome} entrou no carrinho! 🧶",
                "quantidade_carrinho": carrinho.quantidade_total,
                "subtotal": formatar_moeda(carrinho.subtotal),
                "item": {
                    "id": item.pk,
                    "nome": produto.nome,
                    "preco": formatar_moeda(item.preco_calculado),
                    "resumo": item.resumo,
                },
            }
        )

    messages.success(request, f"{produto.nome} entrou no carrinho! 🧶")
    return redirect("pedidos:carrinho")


@require_POST
def atualizar_item(request, pk):
    carrinho = obter_carrinho(request)
    item = get_object_or_404(CarrinhoItem, pk=pk, carrinho=carrinho)

    try:
        quantidade = int(request.POST.get("quantidade", 1))
    except (TypeError, ValueError):
        quantidade = 1

    if quantidade <= 0:
        item.delete()
        messages.info(request, "Item removido do carrinho.")
    else:
        item.quantidade = min(quantidade, 20)
        item.save(update_fields=["quantidade"])

    if _e_ajax(request):
        cupom = cupom_da_sessao(request, carrinho.subtotal)
        return JsonResponse(_resumo_json(carrinho, cupom))
    return redirect("pedidos:carrinho")


@require_POST
def remover_item(request, pk):
    carrinho = obter_carrinho(request)
    item = get_object_or_404(CarrinhoItem, pk=pk, carrinho=carrinho)
    item.delete()

    if _e_ajax(request):
        cupom = cupom_da_sessao(request, carrinho.subtotal)
        return JsonResponse(_resumo_json(carrinho, cupom))

    messages.info(request, "Item removido do carrinho.")
    return redirect("pedidos:carrinho")


@require_POST
def aplicar_cupom(request):
    carrinho = obter_carrinho(request)
    form = CupomForm(request.POST)

    if form.is_valid():
        codigo = form.cleaned_data["codigo"]
        cupom = Cupom.objects.filter(codigo=codigo).first()
        if cupom is None:
            messages.error(request, "Não encontramos esse cupom.")
        elif motivo := cupom.motivo_invalidez(carrinho.subtotal):
            messages.error(request, motivo)
        else:
            request.session[CHAVE_CUPOM_SESSAO] = cupom.codigo
            messages.success(request, f"Cupom {cupom.codigo} aplicado! 💜")
    else:
        messages.error(request, "Informe um código de cupom.")

    return redirect(request.POST.get("proximo") or "pedidos:carrinho")


@require_POST
def remover_cupom(request):
    request.session.pop(CHAVE_CUPOM_SESSAO, None)
    messages.info(request, "Cupom removido.")
    return redirect(request.POST.get("proximo") or "pedidos:carrinho")


# ---------------------------------------------------------------------------
# Checkout
# ---------------------------------------------------------------------------
@login_required
def checkout(request):
    carrinho = obter_carrinho(request)

    for aviso in revalidar_carrinho(carrinho):
        messages.warning(request, aviso)

    if carrinho.vazio:
        messages.info(request, "Seu carrinho está vazio — que tal escolher uma peça?")
        return redirect("catalogo:lista")

    cupom = cupom_da_sessao(request, carrinho.subtotal)
    totais = calcular_totais(carrinho, cupom)
    form = CheckoutForm(request.POST or None, usuario=request.user)

    if request.method == "POST" and form.is_valid():
        pedido = fechar_pedido(
            carrinho=carrinho,
            usuario=request.user,
            endereco=form.endereco_escolhido(),
            forma_pagamento=form.cleaned_data["forma_pagamento"],
            parcelas=int(form.cleaned_data.get("parcelas") or 1),
            cupom=cupom,
            observacoes=form.cleaned_data.get("observacoes", ""),
        )
        request.session.pop(CHAVE_CUPOM_SESSAO, None)
        _enviar_email_confirmacao(pedido)
        messages.success(request, "Pedido recebido! Já vamos separar os fios 🧶")
        return redirect("pedidos:confirmado", numero=pedido.numero)

    contexto = {
        "carrinho": carrinho,
        "itens": carrinho.itens.select_related("produto"),
        "totais": totais,
        "form": form,
        "enderecos": request.user.enderecos.all(),
        "formas_pagamento": Pedido.FormaPagamento.choices,
    }
    return render(request, "pedidos/checkout.html", contexto)


@login_required
def pedido_confirmado(request, numero):
    pedido = get_object_or_404(Pedido, numero=numero, usuario=request.user)
    return render(request, "pedidos/confirmado.html", {"pedido": pedido})


@login_required
def meus_pedidos(request):
    pedidos = (
        Pedido.objects.filter(usuario=request.user)
        .prefetch_related("itens")
        .order_by("-criado_em")
    )
    return render(request, "pedidos/meus_pedidos.html", {"pedidos": pedidos})


@login_required
def detalhe_pedido(request, numero):
    pedido = get_object_or_404(
        Pedido.objects.prefetch_related("itens__produto", "historico"),
        numero=numero,
        usuario=request.user,
    )
    return render(request, "pedidos/detalhe.html", {"pedido": pedido})


def calcular_frete(request):
    """Estimativa de frete por CEP — consumida via `fetch` no checkout."""
    cep = "".join(c for c in request.GET.get("cep", "") if c.isdigit())
    carrinho = obter_carrinho(request, criar=False)
    subtotal = carrinho.subtotal if carrinho else Decimal("0.00")

    if len(cep) != 8:
        return JsonResponse({"ok": False, "erro": "Informe um CEP com 8 dígitos."}, status=400)

    gratis_acima = Decimal(settings.LOJA["frete_gratis_acima_de"])
    if subtotal >= gratis_acima:
        valor, prazo = Decimal("0.00"), settings.LOJA["prazo_envio_dias"]
    else:
        # Tabela própria simplificada por região (primeiro dígito do CEP).
        regiao = int(cep[0])
        acrescimo = Decimal("0.00") if regiao in (0, 1) else Decimal("9.90")
        valor = Decimal(settings.LOJA["frete_padrao"]) + acrescimo
        prazo = settings.LOJA["prazo_envio_dias"] + (0 if regiao in (0, 1) else 3)

    return JsonResponse(
        {
            "ok": True,
            "cep": f"{cep[:5]}-{cep[5:]}",
            "valor": f"{valor:.2f}",
            "valor_formatado": "Grátis" if valor == 0 else formatar_moeda(valor),
            "prazo_dias": prazo,
        }
    )


# ---------------------------------------------------------------------------
# Auxiliares
# ---------------------------------------------------------------------------
def _e_ajax(request) -> bool:
    return (
        request.headers.get("X-Requested-With") == "XMLHttpRequest"
        or request.content_type == "application/json"
    )


def _ler_configuracao(request):
    """Aceita tanto POST de formulário quanto JSON vindo do visualizador 3D."""
    if request.content_type == "application/json":
        try:
            corpo = json.loads(request.body or "{}")
        except json.JSONDecodeError:
            return {}, 1
        return corpo.get("configuracao", {}), corpo.get("quantidade", 1)

    bruto = request.POST.get("configuracao", "{}")
    try:
        configuracao = json.loads(bruto)
    except json.JSONDecodeError:
        configuracao = {}
    return configuracao, request.POST.get("quantidade", 1)


def _resumo_json(carrinho: Carrinho, cupom) -> dict:
    totais = calcular_totais(carrinho, cupom)
    return {
        "ok": True,
        "quantidade_carrinho": carrinho.quantidade_total,
        "subtotal": formatar_moeda(totais["subtotal"]),
        "frete": "Grátis" if totais["frete"] == 0 else formatar_moeda(totais["frete"]),
        "desconto": formatar_moeda(totais["desconto"]),
        "total": formatar_moeda(totais["total"]),
        "vazio": carrinho.vazio,
        "itens": [
            {"id": item.pk, "total": formatar_moeda(item.total), "quantidade": item.quantidade}
            for item in carrinho.itens.all()
        ],
    }


def _enviar_email_confirmacao(pedido: Pedido) -> None:
    corpo = render_to_string("pedidos/email/confirmacao.txt", {"pedido": pedido, "loja": settings.LOJA})
    send_mail(
        subject=f"Recebemos seu pedido {pedido.numero} 💜",
        message=corpo,
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[pedido.usuario.email],
        fail_silently=True,
    )
