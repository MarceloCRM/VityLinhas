"""Views públicas: home, catálogo, produto, busca e páginas institucionais."""

from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from django.views.generic import DetailView, ListView

from personalizacao.models import Cor, PersonalizacaoSalva
from personalizacao.services import (
    configuracao_padrao,
    dados_produto_para_json,
    formatar_moeda,
)

from .forms import AvaliacaoForm, ContatoForm
from .models import Avaliacao, Categoria, Depoimento, Favorito, Produto

ORDENACOES = {
    "relevancia": ("-destaque", "-vendidos", "-criado_em"),
    "vendidos": ("-vendidos", "-criado_em"),
    "menor_preco": ("preco_base",),
    "maior_preco": ("-preco_base",),
    "novidades": ("-criado_em",),
    "prazo": ("prazo_base_dias",),
}


def home(request):
    produtos = Produto.objects.para_vitrine()
    contexto = {
        "destaques": produtos.filter(destaque=True)[:8],
        "novidades": produtos.order_by("-criado_em")[:4],
        "promocoes": produtos.filter(preco_promocional__isnull=False)[:4],
        "categorias": Categoria.objects.filter(ativa=True)[:8],
        "depoimentos": Depoimento.objects.filter(ativo=True)[:6],
        "cores_destaque": Cor.objects.filter(ativa=True)[:14],
    }
    return render(request, "catalogo/home.html", contexto)


class CatalogoView(ListView):
    """Listagem da loja com filtros, ordenação e paginação."""

    model = Produto
    template_name = "catalogo/lista.html"
    context_object_name = "produtos"
    paginate_by = 12

    def get_queryset(self):
        qs = Produto.objects.para_vitrine()
        p = self.request.GET

        if termo := p.get("q", "").strip():
            qs = qs.filter(
                Q(nome__icontains=termo)
                | Q(descricao__icontains=termo)
                | Q(descricao_curta__icontains=termo)
                | Q(categoria__nome__icontains=termo)
            )

        categorias = p.getlist("categoria")
        if self.kwargs.get("slug"):
            categorias = [self.kwargs["slug"]]
        if categorias:
            qs = qs.filter(categoria__slug__in=categorias)

        if cor := p.get("cor"):
            qs = qs.filter(partes__cores__slug=cor).distinct()

        if tamanho := p.get("tamanho"):
            qs = qs.filter(tamanhos__tamanho__iexact=tamanho).distinct()

        if p.get("disponibilidade") == "pronta_entrega":
            qs = qs.filter(pronta_entrega=True)
        elif p.get("disponibilidade") == "personalizavel":
            qs = qs.filter(personalizavel=True)

        if preco_min := _decimal(p.get("preco_min")):
            qs = qs.filter(preco_base__gte=preco_min)
        if preco_max := _decimal(p.get("preco_max")):
            qs = qs.filter(preco_base__lte=preco_max)

        if prazo_max := _inteiro(p.get("prazo_max")):
            qs = qs.filter(prazo_base_dias__lte=prazo_max)

        ordem = ORDENACOES.get(p.get("ordem", "relevancia"), ORDENACOES["relevancia"])
        return qs.order_by(*ordem)

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        parametros = self.request.GET.copy()
        parametros.pop("page", None)

        contexto.update(
            {
                "categorias": Categoria.objects.filter(ativa=True),
                "cores": Cor.objects.filter(ativa=True),
                "tamanhos_disponiveis": ["P", "M", "G"],
                "ordenacoes": [
                    ("relevancia", "Mais relevantes"),
                    ("vendidos", "Mais vendidos"),
                    ("novidades", "Lançamentos"),
                    ("menor_preco", "Menor preço"),
                    ("maior_preco", "Maior preço"),
                    ("prazo", "Ficam prontos antes"),
                ],
                "filtros": self.request.GET,
                "querystring": parametros.urlencode(),
                "categoria_atual": (
                    Categoria.objects.filter(slug=self.kwargs.get("slug")).first()
                    if self.kwargs.get("slug")
                    else None
                ),
                "tem_filtros": any(
                    self.request.GET.get(chave)
                    for chave in (
                        "q", "categoria", "cor", "tamanho", "disponibilidade",
                        "preco_min", "preco_max", "prazo_max",
                    )
                ),
            }
        )
        return contexto


class ProdutoDetailView(DetailView):
    """Página do produto — visualizador 3D + painel de personalização."""

    model = Produto
    template_name = "catalogo/produto_detalhe.html"
    context_object_name = "produto"

    def get_queryset(self):
        return (
            Produto.objects.ativos()
            .select_related("categoria")
            .prefetch_related(
                "imagens",
                "tamanhos",
                "partes__cores_permitidas__cor",
                "avaliacoes__usuario",
            )
        )

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        produto = self.object

        avaliacoes = produto.avaliacoes.filter(aprovada=True).select_related("usuario")
        personalizacao_inicial = configuracao_padrao(produto)

        # Retomar uma personalização salva/compartilhada via ?p=<codigo>
        codigo = self.request.GET.get("p")
        if codigo:
            salva = PersonalizacaoSalva.objects.filter(
                codigo=codigo, produto=produto
            ).first()
            if salva:
                personalizacao_inicial = _config_para_entrada(salva.configuracao_json)
                contexto["personalizacao_carregada"] = salva

        contexto.update(
            {
                "produto_data": dados_produto_para_json(produto),
                "configuracao_inicial": personalizacao_inicial,
                "avaliacoes": avaliacoes[:12],
                "total_avaliacoes": avaliacoes.count(),
                "nota_media": produto.nota_media_calculada(),
                "form_avaliacao": AvaliacaoForm(),
                "relacionados": (
                    Produto.objects.para_vitrine()
                    .filter(categoria=produto.categoria)
                    .exclude(pk=produto.pk)[:4]
                ),
                "favoritado": (
                    self.request.user.is_authenticated
                    and Favorito.objects.filter(
                        usuario=self.request.user, produto=produto
                    ).exists()
                ),
                "inspiracoes": (
                    Avaliacao.objects.filter(
                        produto=produto,
                        aprovada=True,
                        autoriza_exibir_foto=True,
                        foto__isnull=False,
                    ).exclude(foto="")[:6]
                ),
            }
        )
        return contexto


def busca_autocomplete(request):
    """Sugestões da busca — consumido por `fetch` no header."""
    termo = request.GET.get("q", "").strip()
    if len(termo) < 2:
        return JsonResponse({"resultados": []})

    produtos = Produto.objects.ativos().filter(
        Q(nome__icontains=termo) | Q(categoria__nome__icontains=termo)
    )[:6]

    return JsonResponse(
        {
            "resultados": [
                {
                    "nome": p.nome,
                    "url": p.get_absolute_url(),
                    "preco": formatar_moeda(p.preco_vigente),
                    "categoria": p.categoria.nome,
                    "imagem": p.imagem_principal.url if p.imagem_principal else None,
                }
                for p in produtos
            ]
        }
    )


@login_required
@require_POST
def alternar_favorito(request, slug):
    produto = get_object_or_404(Produto, slug=slug, ativo=True)
    favorito, criado = Favorito.objects.get_or_create(
        usuario=request.user, produto=produto
    )
    if not criado:
        favorito.delete()

    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return JsonResponse({"favoritado": criado})

    messages.success(
        request,
        "Adicionado aos favoritos 💜" if criado else "Removido dos favoritos.",
    )
    return redirect(produto.get_absolute_url())


@login_required
@require_POST
def avaliar(request, slug):
    produto = get_object_or_404(Produto, slug=slug, ativo=True)
    ja_comprou = produto.itens_pedido.filter(pedido__usuario=request.user).exists()
    if not ja_comprou:
        messages.error(
            request, "Só quem já recebeu a peça pode avaliar — obrigada pela compreensão!"
        )
        return redirect(produto.get_absolute_url())

    form = AvaliacaoForm(request.POST, request.FILES)
    if form.is_valid():
        avaliacao, _ = Avaliacao.objects.update_or_create(
            produto=produto,
            usuario=request.user,
            defaults={
                "nota": form.cleaned_data["nota"],
                "comentario": form.cleaned_data["comentario"],
                "autoriza_exibir_foto": form.cleaned_data["autoriza_exibir_foto"],
            },
        )
        if form.cleaned_data.get("foto"):
            avaliacao.foto = form.cleaned_data["foto"]
            avaliacao.save(update_fields=["foto"])
        messages.success(request, "Obrigada pela avaliação! 💜")
    else:
        messages.error(request, "Confira os campos da avaliação.")
    return redirect(produto.get_absolute_url())


# ---------------------------------------------------------------------------
# Páginas institucionais
# ---------------------------------------------------------------------------
def sobre(request):
    return render(request, "catalogo/sobre.html")


def contato(request):
    form = ContatoForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.enviar()
        messages.success(
            request, "Recebemos sua mensagem! Respondemos em até 1 dia útil 💜"
        )
        return redirect("catalogo:contato")
    return render(request, "catalogo/contato.html", {"form": form})


PAGINAS_LEGAIS = {
    "trocas": "Política de Trocas e Devoluções",
    "privacidade": "Política de Privacidade",
    "termos": "Termos de Uso",
}


def pagina_legal(request, tipo):
    if tipo not in PAGINAS_LEGAIS:
        return redirect("catalogo:home")
    return render(
        request,
        f"catalogo/legal/{tipo}.html",
        {"titulo_pagina": PAGINAS_LEGAIS[tipo]},
    )


def _decimal(valor):
    try:
        return Decimal(valor) if valor else None
    except (InvalidOperation, TypeError):
        return None


def _inteiro(valor):
    try:
        return int(valor) if valor else None
    except (TypeError, ValueError):
        return None


def _config_para_entrada(snapshot: dict) -> dict:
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
