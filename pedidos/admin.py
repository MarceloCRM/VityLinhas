"""Admin de pedidos — gestão da produção, ficha de produção e cupons."""

import csv

from django.contrib import admin, messages
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, render
from django.urls import path, reverse
from django.utils.html import format_html

from .models import Carrinho, CarrinhoItem, Cupom, HistoricoStatus, Pedido, PedidoItem


class PedidoItemInline(admin.TabularInline):
    model = PedidoItem
    extra = 0
    can_delete = False
    readonly_fields = (
        "produto",
        "produto_nome",
        "configuracao_legivel",
        "preco_unitario",
        "quantidade",
        "prazo_producao_dias",
    )
    fields = readonly_fields
    verbose_name_plural = "Peças do pedido (snapshot da compra)"

    @admin.display(description="personalização")
    def configuracao_legivel(self, obj):
        linhas = []
        for parte in obj.configuracao_json.get("partes", []):
            if not parte.get("incluido", True):
                linhas.append(f"<li>{parte.get('parte')}: <i>não incluída</i></li>")
                continue
            linhas.append(
                '<li>{}: <span style="display:inline-block;width:14px;height:14px;'
                'border-radius:50%;background:{};vertical-align:middle;border:1px solid #ccc">'
                "</span> {} ({})</li>".format(
                    parte.get("parte"),
                    parte.get("hex", "#fff"),
                    parte.get("cor", "—"),
                    parte.get("textura", ""),
                )
            )
        obs = obj.configuracao_json.get("observacao")
        if obs:
            linhas.append(f"<li><b>Bordado:</b> {obs}</li>")
        return format_html(
            "<ul style='margin:0;padding-left:16px'>{}</ul>",
            format_html("".join(linhas)) if linhas else "sem personalização",
        )

    def has_add_permission(self, request, obj=None):
        return False


class HistoricoStatusInline(admin.TabularInline):
    model = HistoricoStatus
    extra = 0
    readonly_fields = ("status", "observacao", "registrado_por", "criado_em")
    fields = readonly_fields
    ordering = ("-criado_em",)

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Pedido)
class PedidoAdmin(admin.ModelAdmin):
    list_display = (
        "numero",
        "usuario",
        "badge_status",
        "valor_total",
        "forma_pagamento",
        "prazo_producao_dias",
        "criado_em",
        "link_ficha",
    )
    list_filter = ("status", "forma_pagamento", "criado_em")
    search_fields = ("numero", "usuario__username", "usuario__email", "codigo_rastreio")
    date_hierarchy = "criado_em"
    inlines = [PedidoItemInline, HistoricoStatusInline]
    readonly_fields = (
        "numero",
        "usuario",
        "valor_produtos",
        "frete",
        "desconto",
        "valor_total",
        "cupom",
        "endereco_texto",
        "destinatario",
        "criado_em",
        "atualizado_em",
        "link_ficha",
    )
    autocomplete_fields = ()
    save_on_top = True

    fieldsets = (
        ("Pedido", {
            "fields": ("numero", "usuario", "status", "criado_em", "atualizado_em", "link_ficha")
        }),
        ("Entrega", {
            "fields": ("destinatario", "endereco_texto", "codigo_rastreio", "prazo_producao_dias")
        }),
        ("Pagamento", {
            "fields": (
                "forma_pagamento", "parcelas", "valor_produtos", "frete",
                "desconto", "cupom", "valor_total",
            )
        }),
        ("Anotações", {"fields": ("observacoes", "anotacoes_internas")}),
    )

    actions = [
        "marcar_em_producao",
        "marcar_em_acabamento",
        "marcar_enviado",
        "marcar_entregue",
        "exportar_csv",
    ]

    CORES_STATUS = {
        Pedido.Status.AGUARDANDO: "#8A7A99",
        Pedido.Status.RECEBIDO: "#9B6FD1",
        Pedido.Status.EM_PRODUCAO: "#E29A3C",
        Pedido.Status.EM_ACABAMENTO: "#D96FA8",
        Pedido.Status.ENVIADO: "#3C87E2",
        Pedido.Status.ENTREGUE: "#2E9E63",
        Pedido.Status.CANCELADO: "#C0392B",
    }

    @admin.display(description="status", ordering="status")
    def badge_status(self, obj):
        return format_html(
            '<span style="background:{};color:#fff;padding:3px 10px;border-radius:999px;'
            'font-size:11px;font-weight:600">{}</span>',
            self.CORES_STATUS.get(obj.status, "#8A7A99"),
            obj.get_status_display(),
        )

    @admin.display(description="ficha")
    def link_ficha(self, obj):
        if not obj.pk:
            return "—"
        url = reverse("admin:pedidos_pedido_ficha", args=[obj.pk])
        return format_html('<a class="button" href="{}" target="_blank">🧾 Ficha de produção</a>', url)

    # --- URLs extras ------------------------------------------------------
    def get_urls(self):
        urls = super().get_urls()
        extras = [
            path(
                "<int:pedido_id>/ficha/",
                self.admin_site.admin_view(self.ficha_de_producao),
                name="pedidos_pedido_ficha",
            ),
        ]
        return extras + urls

    def ficha_de_producao(self, request, pedido_id):
        """Tela imprimível com a configuração exata que a artesã precisa fazer."""
        pedido = get_object_or_404(
            Pedido.objects.prefetch_related("itens__produto"), pk=pedido_id
        )
        contexto = {
            **self.admin_site.each_context(request),
            "title": f"Ficha de produção — {pedido.numero}",
            "pedido": pedido,
            "opts": self.model._meta,
        }
        return render(request, "admin/pedidos/ficha_producao.html", contexto)

    # --- Ações ------------------------------------------------------------
    def _mudar_status(self, request, queryset, status, texto):
        for pedido in queryset:
            pedido.registrar_status(status, texto, por=request.user)
        self.message_user(
            request, f"{queryset.count()} pedido(s) → {texto}", messages.SUCCESS
        )

    @admin.action(description="Marcar como Em produção")
    def marcar_em_producao(self, request, queryset):
        self._mudar_status(request, queryset, Pedido.Status.EM_PRODUCAO, "Em produção")

    @admin.action(description="Marcar como Em acabamento")
    def marcar_em_acabamento(self, request, queryset):
        self._mudar_status(request, queryset, Pedido.Status.EM_ACABAMENTO, "Em acabamento")

    @admin.action(description="Marcar como Enviado")
    def marcar_enviado(self, request, queryset):
        self._mudar_status(request, queryset, Pedido.Status.ENVIADO, "Enviado")

    @admin.action(description="Marcar como Entregue")
    def marcar_entregue(self, request, queryset):
        self._mudar_status(request, queryset, Pedido.Status.ENTREGUE, "Entregue")

    @admin.action(description="Exportar selecionados para CSV")
    def exportar_csv(self, request, queryset):
        resposta = HttpResponse(content_type="text/csv; charset=utf-8")
        resposta["Content-Disposition"] = 'attachment; filename="pedidos.csv"'
        resposta.write("﻿")
        escritor = csv.writer(resposta, delimiter=";")
        escritor.writerow(
            ["Número", "Data", "Cliente", "Status", "Itens", "Frete", "Desconto", "Total"]
        )
        for pedido in queryset.prefetch_related("itens"):
            escritor.writerow(
                [
                    pedido.numero,
                    pedido.criado_em.strftime("%d/%m/%Y %H:%M"),
                    pedido.usuario.get_full_name() or pedido.usuario.username,
                    pedido.get_status_display(),
                    " | ".join(f"{i.quantidade}x {i.produto_nome}" for i in pedido.itens.all()),
                    pedido.frete,
                    pedido.desconto,
                    pedido.valor_total,
                ]
            )
        return resposta

    def save_model(self, request, obj, form, change):
        status_anterior = None
        if change:
            status_anterior = Pedido.objects.filter(pk=obj.pk).values_list("status", flat=True).first()
        super().save_model(request, obj, form, change)
        if status_anterior and status_anterior != obj.status:
            HistoricoStatus.objects.create(
                pedido=obj,
                status=obj.status,
                observacao="Alterado pelo painel.",
                registrado_por=request.user,
            )


@admin.register(Cupom)
class CupomAdmin(admin.ModelAdmin):
    list_display = (
        "codigo", "tipo_desconto", "valor", "valor_minimo",
        "usos", "uso_maximo", "validade_fim", "ativo",
    )
    list_filter = ("tipo_desconto", "ativo")
    list_editable = ("ativo",)
    search_fields = ("codigo", "descricao")
    readonly_fields = ("usos",)


class CarrinhoItemInline(admin.TabularInline):
    model = CarrinhoItem
    extra = 0
    readonly_fields = ("produto", "preco_calculado", "quantidade", "configuracao_json")


@admin.register(Carrinho)
class CarrinhoAdmin(admin.ModelAdmin):
    list_display = ("__str__", "usuario", "quantidade_total", "subtotal", "atualizado_em")
    list_filter = ("finalizado", "atualizado_em")
    inlines = [CarrinhoItemInline]
    readonly_fields = ("chave_sessao", "criado_em", "atualizado_em")
