"""Filtros de apresentação usados nos templates."""

from django import template
from django.utils.safestring import mark_safe

from personalizacao.services import formatar_moeda, texto_prazo

register = template.Library()


@register.filter(name="moeda")
def moeda(valor):
    """{{ produto.preco_base|moeda }} → R$ 129,90"""
    if valor is None or valor == "":
        return "—"
    try:
        return formatar_moeda(valor)
    except (TypeError, ValueError):
        return valor


@register.filter(name="prazo")
def prazo(dias):
    try:
        return texto_prazo(int(dias))
    except (TypeError, ValueError):
        return ""


@register.filter(name="estrelas")
def estrelas(nota):
    """Nota numérica → estrelinhas."""
    try:
        nota = int(round(float(nota)))
    except (TypeError, ValueError):
        nota = 0
    return mark_safe("⭐" * max(0, min(nota, 5)) + '<span class="opacity-30">' + "⭐" * (5 - max(0, min(nota, 5))) + "</span>")


@register.simple_tag(takes_context=True)
def querystring_com(context, **kwargs):
    """Mantém os filtros atuais na URL trocando só o que foi passado."""
    parametros = context["request"].GET.copy()
    for chave, valor in kwargs.items():
        if valor in (None, ""):
            parametros.pop(chave, None)
        else:
            parametros[chave] = valor
    parametros.pop("page", None)
    codificado = parametros.urlencode()
    return f"?{codificado}" if codificado else ""
