"""Admin da personalização — cores, partes e regras de combinação."""

from django.contrib import admin
from django.utils.html import format_html

from .models import (
    Cor,
    ParteCorDisponivel,
    ParteProduto,
    PersonalizacaoSalva,
    VariacaoTamanho,
)


class ParteCorDisponivelInline(admin.TabularInline):
    model = ParteCorDisponivel
    extra = 3
    autocomplete_fields = ("cor",)
    fields = ("cor", "acrescimo_extra", "padrao", "ordem")
    verbose_name = "cor liberada nesta parte"
    verbose_name_plural = "cores liberadas nesta parte"


class ParteProdutoInline(admin.TabularInline):
    """Inline usado dentro do cadastro de Produto."""

    model = ParteProduto
    extra = 1
    fields = (
        "nome_parte",
        "mesh_id_no_modelo",
        "descricao",
        "obrigatoria",
        "permite_remover",
        "ordem",
        "link_cores",
    )
    readonly_fields = ("link_cores",)
    show_change_link = True

    @admin.display(description="cores")
    def link_cores(self, obj):
        if not obj.pk:
            return "Salve para vincular cores"
        return format_html(
            '<a href="/admin/personalizacao/parteproduto/{}/change/">'
            "vincular cores ({}) →</a>",
            obj.pk,
            obj.cores_permitidas.count(),
        )


class VariacaoTamanhoInline(admin.TabularInline):
    model = VariacaoTamanho
    extra = 0
    fields = (
        "tamanho",
        "descricao",
        "fator_escala",
        "acrescimo_preco",
        "acrescimo_dias",
        "padrao",
        "ordem",
    )


@admin.register(Cor)
class CorAdmin(admin.ModelAdmin):
    list_display = (
        "amostra",
        "nome",
        "hex",
        "textura",
        "custo_adicional",
        "estoque_novelos",
        "alerta_estoque",
        "ativa",
    )
    list_display_links = ("amostra", "nome")
    list_editable = ("estoque_novelos", "ativa")
    list_filter = ("textura", "ativa")
    search_fields = ("nome", "hex", "slug")
    prepopulated_fields = {"slug": ("nome",)}
    ordering = ("ordem", "nome")

    @admin.display(description="")
    def amostra(self, obj):
        return format_html(
            '<span style="display:inline-block;width:30px;height:30px;border-radius:50%;'
            'background:{};border:2px solid #E6D9F5;box-shadow:0 2px 6px rgba(0,0,0,.12)"></span>',
            obj.hex,
        )

    @admin.display(description="estoque")
    def alerta_estoque(self, obj):
        if obj.estoque_baixo:
            return format_html('<b style="color:#c0392b">⚠ repor novelos</b>')
        return format_html('<span style="color:#27ae60">ok</span>')


@admin.register(ParteProduto)
class ParteProdutoAdmin(admin.ModelAdmin):
    list_display = ("produto", "nome_parte", "mesh_id_no_modelo", "obrigatoria", "total_cores")
    list_filter = ("obrigatoria", "permite_remover", "produto__categoria")
    search_fields = ("nome_parte", "mesh_id_no_modelo", "produto__nome")
    autocomplete_fields = ("produto",)
    inlines = [ParteCorDisponivelInline]

    @admin.display(description="cores vinculadas")
    def total_cores(self, obj):
        return obj.cores_permitidas.count()


@admin.register(VariacaoTamanho)
class VariacaoTamanhoAdmin(admin.ModelAdmin):
    list_display = ("produto", "tamanho", "descricao", "acrescimo_preco", "acrescimo_dias", "padrao")
    list_filter = ("tamanho", "padrao")
    autocomplete_fields = ("produto",)


@admin.register(PersonalizacaoSalva)
class PersonalizacaoSalvaAdmin(admin.ModelAdmin):
    list_display = ("__str__", "produto", "usuario", "preco_calculado", "codigo", "criado_em")
    list_filter = ("criado_em", "produto__categoria")
    search_fields = ("nome", "codigo", "usuario__username", "produto__nome")
    autocomplete_fields = ("produto", "usuario")
    readonly_fields = ("codigo", "criado_em", "resumo_cores")
