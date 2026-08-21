"""Views de personalização: recálculo no servidor, salvar e compartilhar."""

import json

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from catalogo.models import Produto

from .models import PersonalizacaoSalva
from .services import calcular_personalizacao, dados_produto_para_json


@require_POST
def recalcular(request, slug):
    """
    Revalida a personalização no servidor.

    O JS calcula preço/prazo localmente para dar resposta instantânea, mas este
    endpoint é a fonte da verdade — é ele que o front consulta antes de comprar.
    """
    produto = get_object_or_404(Produto, slug=slug, ativo=True)
    configuracao = _corpo_json(request).get("configuracao", {})
    resultado = calcular_personalizacao(produto, configuracao)
    return JsonResponse(resultado.como_dict(), status=200 if resultado.valido else 400)


@require_POST
def salvar(request, slug):
    """Salva a combinação sem comprar e devolve o link de compartilhamento."""
    produto = get_object_or_404(Produto, slug=slug, ativo=True)
    corpo = _corpo_json(request)
    resultado = calcular_personalizacao(produto, corpo.get("configuracao", {}))

    if not resultado.valido:
        return JsonResponse({"ok": False, "erros": resultado.erros}, status=400)

    salva = PersonalizacaoSalva.objects.create(
        usuario=request.user if request.user.is_authenticated else None,
        produto=produto,
        nome=(corpo.get("nome") or "").strip()[:80],
        configuracao_json=resultado.configuracao,
        preco_calculado=resultado.preco_unitario,
        prazo_estimado_dias=resultado.prazo_dias,
    )

    return JsonResponse(
        {
            "ok": True,
            "codigo": salva.codigo,
            "url": request.build_absolute_uri(salva.get_absolute_url()),
            "mensagem": "Personalização salva! Guarde o link para retomar depois 💜",
        }
    )


@login_required
def minhas_personalizacoes(request):
    personalizacoes = (
        PersonalizacaoSalva.objects.filter(usuario=request.user)
        .select_related("produto")
        .order_by("-criado_em")
    )
    return render(
        request,
        "personalizacao/minhas.html",
        {"personalizacoes": personalizacoes},
    )


@login_required
@require_POST
def excluir(request, pk):
    salva = get_object_or_404(PersonalizacaoSalva, pk=pk, usuario=request.user)
    salva.delete()
    messages.info(request, "Personalização removida.")
    return redirect("personalizacao:minhas")


def compartilhada(request, codigo):
    """Abre uma personalização compartilhada direto no visualizador 3D."""
    salva = get_object_or_404(
        PersonalizacaoSalva.objects.select_related("produto"), codigo=codigo
    )
    if not salva.produto.ativo:
        messages.warning(request, "Essa peça não está mais disponível no catálogo.")
        return redirect("catalogo:lista")

    contexto = {
        "personalizacao": salva,
        "produto": salva.produto,
        "produto_data": dados_produto_para_json(salva.produto),
    }
    return render(request, "personalizacao/compartilhada.html", contexto)


def _corpo_json(request) -> dict:
    if request.content_type == "application/json":
        try:
            return json.loads(request.body or "{}")
        except json.JSONDecodeError:
            return {}
    bruto = request.POST.get("configuracao", "{}")
    try:
        return {"configuracao": json.loads(bruto), "nome": request.POST.get("nome", "")}
    except json.JSONDecodeError:
        return {}
