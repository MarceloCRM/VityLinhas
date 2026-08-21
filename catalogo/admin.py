"""Admin do catálogo — produtos com partes, tamanhos e imagens inline."""

from django.contrib import admin
from django.utils.html import format_html

from personalizacao.admin import ParteProdutoInline, VariacaoTamanhoInline

from .models import Avaliacao, Categoria, Depoimento, Favorito, ImagemProduto, Produto


class ImagemProdutoInline(admin.TabularInline):
    model = ImagemProduto
    extra = 1
    fields = ("imagem", "legenda", "ordem")


@admin.register(Categoria)
class CategoriaAdmin(admin.ModelAdmin):
    list_display = ("nome", "emoji", "total_produtos", "ordem", "ativa")
    list_editable = ("ordem", "ativa")
    prepopulated_fields = {"slug": ("nome",)}
    search_fields = ("nome",)

    @admin.display(description="produtos")
    def total_produtos(self, obj):
        return obj.produtos.count()


@admin.register(Produto)
class ProdutoAdmin(admin.ModelAdmin):
    list_display = (
        "miniatura",
        "nome",
        "categoria",
        "preco_exibicao",
        "prazo_base_dias",
        "partes_cadastradas",
        "tem_modelo_3d",
        "ativo",
        "destaque",
    )
    list_display_links = ("miniatura", "nome")
    list_editable = ("ativo", "destaque")
    list_filter = ("ativo", "destaque", "personalizavel", "pronta_entrega", "categoria")
    search_fields = ("nome", "descricao", "slug")
    prepopulated_fields = {"slug": ("nome",)}
    inlines = [ImagemProdutoInline, ParteProdutoInline, VariacaoTamanhoInline]
    readonly_fields = ("vendidos", "criado_em", "atualizado_em", "previa_3d")
    save_on_top = True

    fieldsets = (
        ("Peça", {
            "fields": (
                "nome", "slug", "categoria", "descricao_curta", "descricao",
                "imagem_principal",
            )
        }),
        ("Preço e prazo", {
            "fields": (
                "preco_base", "preco_promocional", "prazo_base_dias", "vendidos",
            )
        }),
        ("Personalização 3D", {
            "fields": (
                "personalizavel", "modelo_3d", "previa_3d",
                "permite_observacao", "acrescimo_observacao", "dias_observacao",
            ),
            "description": (
                "Suba o modelo <code>.glb</code> e cadastre abaixo as partes, "
                "usando o nome exato do mesh dentro do arquivo."
            ),
        }),
        ("Publicação", {
            "fields": ("ativo", "destaque", "pronta_entrega")
        }),
        ("SEO", {
            "classes": ("collapse",),
            "fields": ("meta_titulo", "meta_descricao"),
        }),
        ("Datas", {"classes": ("collapse",), "fields": ("criado_em", "atualizado_em")}),
    )

    actions = ["ativar", "desativar", "marcar_destaque"]

    @admin.display(description="")
    def miniatura(self, obj):
        if obj.imagem_principal:
            return format_html(
                '<img src="{}" style="width:52px;height:52px;object-fit:cover;'
                'border-radius:14px;">',
                obj.imagem_principal.url,
            )
        return format_html('<span style="font-size:26px">🧶</span>')

    @admin.display(description="preço")
    def preco_exibicao(self, obj):
        if obj.em_promocao:
            return format_html(
                '<s style="color:#8A7A99">R$ {}</s> <b style="color:#9B6FD1">R$ {}</b>',
                obj.preco_base,
                obj.preco_promocional,
            )
        return f"R$ {obj.preco_base}"

    @admin.display(description="partes")
    def partes_cadastradas(self, obj):
        return obj.partes.count()

    @admin.display(description="3D", boolean=True)
    def tem_modelo_3d(self, obj):
        return bool(obj.modelo_3d)

    @admin.display(description="Pré-visualizar")
    def previa_3d(self, obj):
        if not obj.pk:
            return "Salve a peça para pré-visualizar."
        return format_html(
            '<a class="button" href="{}" target="_blank">Abrir no visualizador 3D →</a>',
            obj.get_absolute_url(),
        )

    @admin.action(description="Ativar peças selecionadas")
    def ativar(self, request, queryset):
        self.message_user(request, f"{queryset.update(ativo=True)} peça(s) ativada(s).")

    @admin.action(description="Desativar peças selecionadas")
    def desativar(self, request, queryset):
        self.message_user(request, f"{queryset.update(ativo=False)} peça(s) desativada(s).")

    @admin.action(description="Colocar em destaque na home")
    def marcar_destaque(self, request, queryset):
        self.message_user(request, f"{queryset.update(destaque=True)} peça(s) em destaque.")


@admin.register(Avaliacao)
class AvaliacaoAdmin(admin.ModelAdmin):
    list_display = ("produto", "usuario", "nota", "aprovada", "criado_em")
    list_filter = ("aprovada", "nota", "criado_em")
    list_editable = ("aprovada",)
    search_fields = ("produto__nome", "usuario__username", "comentario")
    autocomplete_fields = ("produto", "usuario")


@admin.register(Depoimento)
class DepoimentoAdmin(admin.ModelAdmin):
    list_display = ("nome", "cidade", "nota", "ordem", "ativo")
    list_editable = ("ordem", "ativo")


@admin.register(Favorito)
class FavoritoAdmin(admin.ModelAdmin):
    list_display = ("usuario", "produto", "criado_em")
    autocomplete_fields = ("usuario", "produto")
