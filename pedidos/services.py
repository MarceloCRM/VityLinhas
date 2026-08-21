"""Regras do carrinho, cupom, frete e fechamento de pedido."""

from decimal import Decimal

from django.conf import settings
from django.db import transaction
from django.db.models import F

from catalogo.models import Produto
from personalizacao.services import calcular_personalizacao, formatar_moeda

from .models import Carrinho, CarrinhoItem, Cupom, HistoricoStatus, Pedido, PedidoItem

CHAVE_CUPOM_SESSAO = "cupom_codigo"
CHAVE_CARRINHO_SESSAO = "carrinho_id"


# ---------------------------------------------------------------------------
# Carrinho
# ---------------------------------------------------------------------------
def obter_carrinho(request, criar=True) -> Carrinho | None:
    """Carrinho da sessão ou do usuário logado, criando se necessário."""
    if request.user.is_authenticated:
        carrinho = (
            Carrinho.objects.filter(usuario=request.user, finalizado=False)
            .order_by("-atualizado_em")
            .first()
        )
        if carrinho is None and criar:
            carrinho = Carrinho.objects.create(usuario=request.user)
        return carrinho

    # O carrinho anônimo é guardado pelo id **dentro** da sessão: o login roda
    # `cycle_key()` e troca a chave da sessão, mas os dados são preservados.
    carrinho = _carrinho_anonimo_da_sessao(request)
    if carrinho is None and criar:
        if not request.session.session_key:
            request.session.create()
        carrinho = Carrinho.objects.create(chave_sessao=request.session.session_key)
        request.session[CHAVE_CARRINHO_SESSAO] = carrinho.pk
    return carrinho


def _carrinho_anonimo_da_sessao(request) -> Carrinho | None:
    carrinho_id = request.session.get(CHAVE_CARRINHO_SESSAO)
    if not carrinho_id:
        return None
    return Carrinho.objects.filter(
        pk=carrinho_id, usuario__isnull=True, finalizado=False
    ).first()


def mesclar_carrinho_da_sessao(request, usuario) -> None:
    """Ao logar, o carrinho anônimo é incorporado ao carrinho do cliente."""
    anonimo = _carrinho_anonimo_da_sessao(request)
    request.session.pop(CHAVE_CARRINHO_SESSAO, None)
    if anonimo is None:
        return

    do_usuario = (
        Carrinho.objects.filter(usuario=usuario, finalizado=False)
        .order_by("-atualizado_em")
        .first()
    )
    if do_usuario is None:
        anonimo.usuario = usuario
        anonimo.chave_sessao = ""
        anonimo.save(update_fields=["usuario", "chave_sessao"])
    else:
        do_usuario.mesclar(anonimo)


def adicionar_item(carrinho: Carrinho, produto, configuracao: dict, quantidade: int = 1):
    """
    Adiciona um item revalidando preço e prazo no servidor.

    Devolve `(item, resultado)`. Se `resultado` for inválido, nada é gravado.
    """
    resultado = calcular_personalizacao(produto, configuracao)
    if not resultado.valido:
        return None, resultado

    quantidade = max(1, min(int(quantidade or 1), 20))

    # Mesma peça com a mesma personalização soma quantidade em vez de duplicar.
    existente = next(
        (
            item
            for item in carrinho.itens.filter(produto=produto)
            if _mesma_configuracao(item.configuracao_json, resultado.configuracao)
        ),
        None,
    )
    if existente:
        existente.quantidade = min(existente.quantidade + quantidade, 20)
        existente.preco_calculado = resultado.preco_unitario
        existente.prazo_dias = resultado.prazo_dias
        existente.save()
        carrinho.save(update_fields=["atualizado_em"])
        return existente, resultado

    item = CarrinhoItem.objects.create(
        carrinho=carrinho,
        produto=produto,
        configuracao_json=resultado.configuracao,
        preco_calculado=resultado.preco_unitario,
        prazo_dias=resultado.prazo_dias,
        quantidade=quantidade,
    )
    carrinho.save(update_fields=["atualizado_em"])
    return item, resultado


def _mesma_configuracao(a: dict, b: dict) -> bool:
    def chave(config):
        partes = sorted(
            (p.get("parte_id"), p.get("cor_id"), p.get("incluido", True))
            for p in (config or {}).get("partes", [])
        )
        return (
            (config or {}).get("tamanho_id"),
            (config or {}).get("observacao", ""),
            partes,
        )

    return chave(a) == chave(b)


def revalidar_carrinho(carrinho: Carrinho) -> list[str]:
    """
    Recalcula todos os itens contra o cadastro atual.

    Chamado antes do checkout: se a artesã mudou um preço ou desativou uma cor,
    o cliente é avisado em vez de comprar com valor defasado.
    """
    avisos = []
    for item in carrinho.itens.select_related("produto"):
        if not item.produto.ativo:
            avisos.append(f"“{item.produto.nome}” saiu do catálogo e foi removido.")
            item.delete()
            continue

        entrada = _configuracao_de_entrada(item.configuracao_json)
        resultado = calcular_personalizacao(item.produto, entrada)
        if not resultado.valido:
            avisos.append(
                f"A personalização de “{item.produto.nome}” não está mais disponível "
                f"e o item foi removido. ({' '.join(resultado.erros)})"
            )
            item.delete()
            continue

        if resultado.preco_unitario != item.preco_calculado:
            avisos.append(
                f"O preço de “{item.produto.nome}” foi atualizado para "
                f"{formatar_moeda(resultado.preco_unitario)}."
            )
        item.configuracao_json = resultado.configuracao
        item.preco_calculado = resultado.preco_unitario
        item.prazo_dias = resultado.prazo_dias
        item.save(update_fields=["configuracao_json", "preco_calculado", "prazo_dias"])
    return avisos


def _configuracao_de_entrada(snapshot: dict) -> dict:
    """Converte um snapshot gravado de volta ao formato de entrada."""
    return {
        "tamanho_id": (snapshot or {}).get("tamanho_id"),
        "observacao": (snapshot or {}).get("observacao", ""),
        "partes": [
            {
                "parte_id": p.get("parte_id"),
                "cor_id": p.get("cor_id"),
                "incluido": p.get("incluido", True),
            }
            for p in (snapshot or {}).get("partes", [])
        ],
    }


# ---------------------------------------------------------------------------
# Cupom e totais
# ---------------------------------------------------------------------------
def cupom_da_sessao(request, subtotal: Decimal) -> Cupom | None:
    codigo = request.session.get(CHAVE_CUPOM_SESSAO)
    if not codigo:
        return None
    cupom = Cupom.objects.filter(codigo=codigo.upper()).first()
    if cupom is None or not cupom.valido_para(subtotal):
        request.session.pop(CHAVE_CUPOM_SESSAO, None)
        return None
    return cupom


def calcular_totais(carrinho: Carrinho, cupom: Cupom | None = None) -> dict:
    subtotal = carrinho.subtotal
    frete = carrinho.frete_estimado()
    desconto = Decimal("0.00")

    if cupom:
        desconto, frete = cupom.calcular_desconto(subtotal, frete)

    total = (subtotal - desconto + frete).quantize(Decimal("0.01"))
    return {
        "subtotal": subtotal,
        "frete": frete,
        "desconto": desconto,
        "total": max(total, Decimal("0.00")),
        "cupom": cupom,
        "frete_gratis_acima_de": Decimal(settings.LOJA["frete_gratis_acima_de"]),
        "falta_para_frete_gratis": max(
            Decimal(settings.LOJA["frete_gratis_acima_de"]) - subtotal, Decimal("0.00")
        ),
        "prazo_producao": carrinho.prazo_producao,
    }


# ---------------------------------------------------------------------------
# Fechamento do pedido
# ---------------------------------------------------------------------------
@transaction.atomic
def fechar_pedido(
    *,
    carrinho: Carrinho,
    usuario,
    endereco,
    forma_pagamento: str,
    parcelas: int = 1,
    cupom: Cupom | None = None,
    observacoes: str = "",
) -> Pedido:
    """Converte o carrinho em pedido, gravando o snapshot de cada peça."""
    if carrinho.vazio:
        raise ValueError("O carrinho está vazio.")

    totais = calcular_totais(carrinho, cupom)

    pedido = Pedido.objects.create(
        usuario=usuario,
        status=Pedido.Status.RECEBIDO,
        forma_pagamento=forma_pagamento,
        parcelas=parcelas,
        endereco_entrega=endereco,
        endereco_texto=endereco.linha_completa() if endereco else "",
        destinatario=endereco.destinatario if endereco else usuario.get_full_name(),
        valor_produtos=totais["subtotal"],
        frete=totais["frete"],
        desconto=totais["desconto"],
        valor_total=totais["total"],
        cupom=cupom,
        prazo_producao_dias=carrinho.prazo_producao,
        observacoes=observacoes,
    )

    for item in carrinho.itens.select_related("produto"):
        PedidoItem.objects.create(
            pedido=pedido,
            produto=item.produto,
            produto_nome=item.produto.nome,
            configuracao_json=item.configuracao_json,
            preco_unitario=item.preco_calculado,
            quantidade=item.quantidade,
            prazo_producao_dias=item.prazo_dias,
        )
        Produto.objects.filter(pk=item.produto_id).update(
            vendidos=F("vendidos") + item.quantidade
        )

    if cupom:
        Cupom.objects.filter(pk=cupom.pk).update(usos=F("usos") + 1)

    HistoricoStatus.objects.create(
        pedido=pedido,
        status=Pedido.Status.RECEBIDO,
        observacao="Pedido recebido pelo ateliê.",
    )

    carrinho.itens.all().delete()
    carrinho.finalizado = True
    carrinho.save(update_fields=["finalizado"])

    return pedido
