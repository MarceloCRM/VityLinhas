"""
Regras de negócio da personalização.

Funções puras e testáveis: dado um `Produto` e uma configuração vinda do
navegador, produzem o snapshot normalizado, o preço e o prazo.

**Nunca** confiar em preço/prazo enviados pelo cliente — tudo é recalculado aqui
antes de gravar no carrinho ou no pedido (CLAUDE.md §6 e §8).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal

from django.conf import settings

from catalogo.models import Produto

from .models import ParteProduto

LIMITE_OBSERVACAO = 120


class ErroPersonalizacao(ValueError):
    """Configuração inválida enviada pelo cliente."""


@dataclass
class ResultadoPersonalizacao:
    """Saída da validação: snapshot + preço + prazo, ou os erros encontrados."""

    produto: Produto
    configuracao: dict = field(default_factory=dict)
    preco_unitario: Decimal = Decimal("0.00")
    prazo_dias: int = 0
    erros: list[str] = field(default_factory=list)

    @property
    def valido(self) -> bool:
        return not self.erros

    def como_dict(self) -> dict:
        return {
            "valido": self.valido,
            "erros": self.erros,
            "preco": f"{self.preco_unitario:.2f}",
            "preco_formatado": formatar_moeda(self.preco_unitario),
            "prazo_dias": self.prazo_dias,
            "prazo_texto": texto_prazo(self.prazo_dias),
            "configuracao": self.configuracao,
        }


# ---------------------------------------------------------------------------
# Formatação
# ---------------------------------------------------------------------------
def formatar_moeda(valor: Decimal | float | int) -> str:
    """R$ 1.234,56 — sem depender de locale do sistema operacional."""
    valor = Decimal(str(valor)).quantize(Decimal("0.01"))
    inteiro, _, centavos = f"{valor:.2f}".partition(".")
    negativo = inteiro.startswith("-")
    inteiro = inteiro.lstrip("-")
    grupos = []
    while len(inteiro) > 3:
        grupos.insert(0, inteiro[-3:])
        inteiro = inteiro[:-3]
    grupos.insert(0, inteiro)
    return f"{'-' if negativo else ''}R$ {'.'.join(grupos)},{centavos}"


def texto_prazo(dias: int) -> str:
    envio = settings.LOJA.get("prazo_envio_dias", 5)
    if dias <= 0:
        return "Pronta entrega — envio em até 2 dias úteis"
    return f"{dias} dias de produção + até {envio} dias de envio"


# ---------------------------------------------------------------------------
# Dados para o visualizador 3D
# ---------------------------------------------------------------------------
def dados_produto_para_json(produto: Produto) -> dict:
    """
    Payload injetado no template com `json_script` e lido por `viewer3d.js`.

    Contém tudo o que o navegador precisa para montar o painel, trocar cores no
    modelo 3D e calcular preço/prazo em tempo real — sem endpoint de API.
    """
    partes = []
    for parte in produto.partes.all().prefetch_related("cores_permitidas__cor"):
        cores = []
        for disponivel in parte.cores_disponiveis():
            cor = disponivel.cor
            cores.append(
                {
                    "id": cor.pk,
                    "nome": cor.nome,
                    "slug": cor.slug,
                    "hex": cor.hex,
                    "textura": cor.textura,
                    "textura_label": cor.get_textura_display(),
                    "rugosidade": cor.brilho_material,
                    "custo_adicional": float(disponivel.custo_total),
                    "dias_adicionais": cor.dias_adicionais,
                    "padrao": disponivel.padrao,
                    "amostra": cor.imagem_amostra.url if cor.imagem_amostra else None,
                    "estoque_baixo": cor.estoque_baixo,
                }
            )
        partes.append(
            {
                "id": parte.pk,
                "nome": parte.nome_parte,
                "mesh": parte.mesh_id_no_modelo,
                "descricao": parte.descricao,
                "obrigatoria": parte.obrigatoria,
                "permite_remover": parte.permite_remover,
                "cores": cores,
            }
        )

    tamanhos = [
        {
            "id": t.pk,
            "tamanho": t.tamanho,
            "descricao": t.descricao,
            "escala": float(t.fator_escala),
            "acrescimo_preco": float(t.acrescimo_preco),
            "acrescimo_dias": t.acrescimo_dias,
            "padrao": t.padrao,
        }
        for t in produto.tamanhos.all()
    ]

    return {
        "id": produto.pk,
        "slug": produto.slug,
        "nome": produto.nome,
        "preco_base": float(produto.preco_vigente),
        "prazo_base_dias": produto.prazo_base_dias,
        "modelo_3d": produto.modelo_3d.url if produto.modelo_3d else None,
        "personalizavel": produto.personalizavel,
        "permite_observacao": produto.permite_observacao,
        "acrescimo_observacao": float(produto.acrescimo_observacao),
        "dias_observacao": produto.dias_observacao,
        "limite_observacao": LIMITE_OBSERVACAO,
        "partes": partes,
        "tamanhos": tamanhos,
        "galeria": [
            {"url": img.imagem.url, "legenda": img.legenda}
            for img in produto.imagens.all()
        ],
    }


def configuracao_padrao(produto: Produto) -> dict:
    """Configuração inicial sugerida (cores marcadas como padrão)."""
    partes = []
    for parte in produto.partes.all():
        disponiveis = list(parte.cores_disponiveis())
        if not disponiveis:
            continue
        escolhida = next((d for d in disponiveis if d.padrao), disponiveis[0])
        partes.append(
            {"parte_id": parte.pk, "cor_id": escolhida.cor_id, "incluido": True}
        )

    tamanho = produto.tamanhos.filter(padrao=True).first() or produto.tamanhos.first()
    return {
        "tamanho_id": tamanho.pk if tamanho else None,
        "partes": partes,
        "observacao": "",
    }


# ---------------------------------------------------------------------------
# Validação e cálculo (a fonte da verdade)
# ---------------------------------------------------------------------------
def calcular_personalizacao(produto: Produto, configuracao: dict | None) -> ResultadoPersonalizacao:
    """
    Valida a configuração enviada pelo cliente e devolve o snapshot autoritativo.

    A entrada aceita é sempre no formato:
        {"tamanho_id": 3, "partes": [{"parte_id": 1, "cor_id": 7, "incluido": true}],
         "observacao": "Bordar nome 'Alice'"}

    A saída é o snapshot rico (nomes e hex incluídos) que vai para o carrinho, o
    pedido e a ficha de produção — resistente a alterações posteriores no cadastro.
    """
    resultado = ResultadoPersonalizacao(produto=produto)
    configuracao = configuracao or {}

    if not isinstance(configuracao, dict):
        resultado.erros.append("Configuração em formato inválido.")
        return resultado

    preco = Decimal(produto.preco_vigente)
    prazo = int(produto.prazo_base_dias)

    snapshot = {
        "produto_id": produto.pk,
        "produto_slug": produto.slug,
        "produto_nome": produto.nome,
        "tamanho": None,
        "tamanho_id": None,
        "escala": 1.0,
        "partes": [],
        "observacao": "",
    }

    # --- Tamanho -----------------------------------------------------------
    tamanhos = list(produto.tamanhos.all())
    if tamanhos:
        tamanho_id = _para_int(configuracao.get("tamanho_id"))
        tamanho = next((t for t in tamanhos if t.pk == tamanho_id), None)
        if tamanho is None:
            tamanho = next((t for t in tamanhos if t.padrao), None)
            if tamanho_id is not None:
                resultado.erros.append("Tamanho indisponível para esta peça.")
        if tamanho is None:
            resultado.erros.append("Escolha um tamanho para a peça.")
        else:
            preco += tamanho.acrescimo_preco
            prazo += tamanho.acrescimo_dias
            snapshot.update(
                {
                    "tamanho": tamanho.tamanho,
                    "tamanho_id": tamanho.pk,
                    "tamanho_descricao": tamanho.descricao,
                    "escala": float(tamanho.fator_escala),
                }
            )

    # --- Partes e cores ----------------------------------------------------
    escolhas = {}
    for item in configuracao.get("partes") or []:
        if not isinstance(item, dict):
            continue
        parte_id = _para_int(item.get("parte_id"))
        if parte_id is not None:
            escolhas[parte_id] = item

    partes = list(
        ParteProduto.objects.filter(produto=produto).prefetch_related(
            "cores_permitidas__cor"
        )
    )

    for parte in partes:
        escolha = escolhas.get(parte.pk, {})
        incluido = bool(escolha.get("incluido", True))

        if not incluido:
            if parte.obrigatoria and not parte.permite_remover:
                resultado.erros.append(
                    f"A parte “{parte.nome_parte}” não pode ser removida."
                )
                continue
            snapshot["partes"].append(
                {
                    "parte_id": parte.pk,
                    "parte": parte.nome_parte,
                    "mesh": parte.mesh_id_no_modelo,
                    "incluido": False,
                }
            )
            continue

        cor_id = _para_int(escolha.get("cor_id"))
        disponiveis = {d.cor_id: d for d in parte.cores_disponiveis()}

        if cor_id is None or cor_id not in disponiveis:
            if parte.obrigatoria:
                resultado.erros.append(
                    f"Escolha uma cor para “{parte.nome_parte}”."
                )
                continue
            # Parte opcional que o cliente não removeu nem escolheu cor: a peça
            # é feita com a cor padrão (e o acréscimo dela entra no preço).
            padrao = next((d for d in disponiveis.values() if d.padrao), None)
            if padrao is None:
                continue
            disponivel = padrao
        else:
            disponivel = disponiveis[cor_id]

        cor = disponivel.cor
        preco += disponivel.custo_total
        prazo += cor.dias_adicionais

        snapshot["partes"].append(
            {
                "parte_id": parte.pk,
                "parte": parte.nome_parte,
                "mesh": parte.mesh_id_no_modelo,
                "cor_id": cor.pk,
                "cor": cor.nome,
                "cor_slug": cor.slug,
                "hex": cor.hex,
                "textura": cor.get_textura_display(),
                "rugosidade": cor.brilho_material,
                "acrescimo": float(disponivel.custo_total),
                "incluido": True,
            }
        )

    # --- Observação / bordado ---------------------------------------------
    observacao = (configuracao.get("observacao") or "").strip()
    if observacao:
        if not produto.permite_observacao:
            resultado.erros.append("Esta peça não aceita bordado personalizado.")
        elif len(observacao) > LIMITE_OBSERVACAO:
            resultado.erros.append(
                f"A observação deve ter no máximo {LIMITE_OBSERVACAO} caracteres."
            )
        else:
            snapshot["observacao"] = observacao
            preco += produto.acrescimo_observacao
            prazo += produto.dias_observacao

    preco = preco.quantize(Decimal("0.01"))
    snapshot["preco_calculado"] = float(preco)
    snapshot["prazo_estimado_dias"] = prazo

    resultado.configuracao = snapshot
    resultado.preco_unitario = preco
    resultado.prazo_dias = prazo
    return resultado


def calcular_ou_erro(produto: Produto, configuracao: dict | None) -> ResultadoPersonalizacao:
    """Igual a `calcular_personalizacao`, mas levanta exceção se inválido."""
    resultado = calcular_personalizacao(produto, configuracao)
    if not resultado.valido:
        raise ErroPersonalizacao(" ".join(resultado.erros))
    return resultado


def resumo_legivel(configuracao: dict) -> str:
    """Uma linha descrevendo a personalização — usada em listagens e e-mails."""
    if not configuracao:
        return ""
    partes = [
        f"{p['parte']}: {p['cor']}"
        for p in configuracao.get("partes", [])
        if p.get("incluido") and p.get("cor")
    ]
    removidas = [
        f"sem {p['parte'].lower()}"
        for p in configuracao.get("partes", [])
        if not p.get("incluido")
    ]
    pedacos = []
    if configuracao.get("tamanho"):
        pedacos.append(f"Tamanho {configuracao['tamanho']}")
    pedacos.extend(partes)
    pedacos.extend(removidas)
    if configuracao.get("observacao"):
        pedacos.append(f"obs.: {configuracao['observacao']}")
    return " · ".join(pedacos)


def _para_int(valor):
    try:
        return int(valor)
    except (TypeError, ValueError):
        return None
