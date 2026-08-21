"""Carrinho, cupons, pedidos e histórico de produção."""

from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils import timezone

from catalogo.models import Produto


class Carrinho(models.Model):
    """Carrinho persistente: por sessão enquanto anônimo, por usuário após login."""

    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="usuário",
        on_delete=models.CASCADE,
        related_name="carrinhos",
        null=True,
        blank=True,
    )
    chave_sessao = models.CharField("chave da sessão", max_length=40, blank=True, db_index=True)
    finalizado = models.BooleanField("finalizado", default=False)
    criado_em = models.DateTimeField("criado em", auto_now_add=True)
    atualizado_em = models.DateTimeField("atualizado em", auto_now=True)

    class Meta:
        verbose_name = "carrinho"
        verbose_name_plural = "carrinhos"
        ordering = ["-atualizado_em"]

    def __str__(self):
        dono = self.usuario or f"sessão {self.chave_sessao[:8]}"
        return f"Carrinho de {dono}"

    @property
    def quantidade_total(self) -> int:
        return sum(item.quantidade for item in self.itens.all())

    @property
    def subtotal(self) -> Decimal:
        return sum(
            (item.total for item in self.itens.all()), Decimal("0.00")
        ).quantize(Decimal("0.01"))

    @property
    def prazo_producao(self) -> int:
        """O pedido só fica pronto quando a peça mais demorada ficar pronta."""
        return max((item.prazo_dias for item in self.itens.all()), default=0)

    @property
    def vazio(self) -> bool:
        return not self.itens.exists()

    def frete_estimado(self) -> Decimal:
        gratis_acima = Decimal(settings.LOJA["frete_gratis_acima_de"])
        if self.subtotal >= gratis_acima:
            return Decimal("0.00")
        return Decimal(settings.LOJA["frete_padrao"])

    def mesclar(self, outro: "Carrinho") -> None:
        """Traz os itens de `outro` para este carrinho (usado no login)."""
        if outro.pk == self.pk:
            return
        for item in outro.itens.all():
            item.carrinho = self
            item.save(update_fields=["carrinho"])
        outro.delete()


class CarrinhoItem(models.Model):
    carrinho = models.ForeignKey(
        Carrinho, verbose_name="carrinho", on_delete=models.CASCADE, related_name="itens"
    )
    produto = models.ForeignKey(
        Produto, verbose_name="produto", on_delete=models.CASCADE, related_name="itens_carrinho"
    )
    configuracao_json = models.JSONField("personalização", default=dict, blank=True)
    preco_calculado = models.DecimalField("preço unitário", max_digits=9, decimal_places=2)
    prazo_dias = models.PositiveIntegerField("prazo de produção (dias)", default=0)
    quantidade = models.PositiveIntegerField("quantidade", default=1)
    criado_em = models.DateTimeField("criado em", auto_now_add=True)

    class Meta:
        verbose_name = "item do carrinho"
        verbose_name_plural = "itens do carrinho"
        ordering = ["criado_em"]

    def __str__(self):
        return f"{self.quantidade}× {self.produto.nome}"

    @property
    def total(self) -> Decimal:
        return (self.preco_calculado * self.quantidade).quantize(Decimal("0.01"))

    @property
    def resumo(self) -> str:
        from personalizacao.services import resumo_legivel

        return resumo_legivel(self.configuracao_json)

    @property
    def partes_configuradas(self):
        return [
            p for p in self.configuracao_json.get("partes", []) if p.get("incluido")
        ]


class Cupom(models.Model):
    class Tipo(models.TextChoices):
        PERCENTUAL = "percentual", "Percentual (%)"
        FIXO = "fixo", "Valor fixo (R$)"
        FRETE_GRATIS = "frete_gratis", "Frete grátis"

    codigo = models.CharField("código", max_length=30, unique=True)
    descricao = models.CharField("descrição", max_length=140, blank=True)
    tipo_desconto = models.CharField(
        "tipo de desconto", max_length=20, choices=Tipo.choices, default=Tipo.PERCENTUAL
    )
    valor = models.DecimalField(
        "valor", max_digits=9, decimal_places=2, default=Decimal("0.00")
    )
    valor_minimo = models.DecimalField(
        "valor mínimo da compra", max_digits=9, decimal_places=2, default=Decimal("0.00")
    )
    validade_inicio = models.DateTimeField("válido a partir de", null=True, blank=True)
    validade_fim = models.DateTimeField("válido até", null=True, blank=True)
    uso_maximo = models.PositiveIntegerField(
        "usos máximos", default=0, help_text="0 = ilimitado"
    )
    usos = models.PositiveIntegerField("usos realizados", default=0)
    ativo = models.BooleanField("ativo", default=True)

    class Meta:
        verbose_name = "cupom"
        verbose_name_plural = "cupons"
        ordering = ["-id"]

    def __str__(self):
        return self.codigo

    def save(self, *args, **kwargs):
        self.codigo = self.codigo.strip().upper()
        super().save(*args, **kwargs)

    def motivo_invalidez(self, subtotal: Decimal) -> str | None:
        agora = timezone.now()
        if not self.ativo:
            return "Este cupom não está mais ativo."
        if self.validade_inicio and agora < self.validade_inicio:
            return "Este cupom ainda não começou a valer."
        if self.validade_fim and agora > self.validade_fim:
            return "Este cupom expirou."
        if self.uso_maximo and self.usos >= self.uso_maximo:
            return "Este cupom já atingiu o limite de usos."
        if subtotal < self.valor_minimo:
            from personalizacao.services import formatar_moeda

            return f"Válido em compras a partir de {formatar_moeda(self.valor_minimo)}."
        return None

    def valido_para(self, subtotal: Decimal) -> bool:
        return self.motivo_invalidez(subtotal) is None

    def calcular_desconto(self, subtotal: Decimal, frete: Decimal) -> tuple[Decimal, Decimal]:
        """Devolve (desconto_em_produtos, frete_final)."""
        if not self.valido_para(subtotal):
            return Decimal("0.00"), frete
        if self.tipo_desconto == self.Tipo.FRETE_GRATIS:
            return Decimal("0.00"), Decimal("0.00")
        if self.tipo_desconto == self.Tipo.PERCENTUAL:
            desconto = (subtotal * self.valor / Decimal("100")).quantize(Decimal("0.01"))
        else:
            desconto = self.valor
        return min(desconto, subtotal), frete


class Pedido(models.Model):
    class Status(models.TextChoices):
        AGUARDANDO = "aguardando", "Aguardando pagamento"
        RECEBIDO = "recebido", "Recebido"
        EM_PRODUCAO = "em_producao", "Em produção"
        EM_ACABAMENTO = "em_acabamento", "Em acabamento"
        ENVIADO = "enviado", "Enviado"
        ENTREGUE = "entregue", "Entregue"
        CANCELADO = "cancelado", "Cancelado"

    class FormaPagamento(models.TextChoices):
        PIX = "pix", "Pix"
        CARTAO = "cartao", "Cartão de crédito"
        BOLETO = "boleto", "Boleto bancário"

    numero = models.CharField("número do pedido", max_length=16, unique=True, blank=True)
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="cliente",
        on_delete=models.PROTECT,
        related_name="pedidos",
    )
    status = models.CharField(
        "status", max_length=20, choices=Status.choices, default=Status.RECEBIDO
    )
    forma_pagamento = models.CharField(
        "forma de pagamento", max_length=20, choices=FormaPagamento.choices
    )
    parcelas = models.PositiveSmallIntegerField("parcelas", default=1)

    endereco_entrega = models.ForeignKey(
        "contas.Endereco",
        verbose_name="endereço de entrega",
        on_delete=models.PROTECT,
        related_name="pedidos",
        null=True,
        blank=True,
    )
    # Snapshot do endereço — o pedido não pode mudar se o cliente editar o cadastro.
    endereco_texto = models.CharField("endereço (snapshot)", max_length=300, blank=True)
    destinatario = models.CharField("destinatário", max_length=120, blank=True)

    valor_produtos = models.DecimalField("total em produtos", max_digits=10, decimal_places=2)
    frete = models.DecimalField("frete", max_digits=9, decimal_places=2, default=Decimal("0.00"))
    desconto = models.DecimalField("desconto", max_digits=9, decimal_places=2, default=Decimal("0.00"))
    valor_total = models.DecimalField("valor total", max_digits=10, decimal_places=2)
    cupom = models.ForeignKey(
        Cupom,
        verbose_name="cupom",
        on_delete=models.PROTECT,
        related_name="pedidos",
        null=True,
        blank=True,
    )

    prazo_producao_dias = models.PositiveIntegerField("prazo de produção (dias)", default=0)
    codigo_rastreio = models.CharField("código de rastreio", max_length=60, blank=True)
    observacoes = models.TextField("observações do cliente", blank=True)
    anotacoes_internas = models.TextField("anotações da produção", blank=True)

    criado_em = models.DateTimeField("criado em", auto_now_add=True)
    atualizado_em = models.DateTimeField("atualizado em", auto_now=True)

    class Meta:
        verbose_name = "pedido"
        verbose_name_plural = "pedidos"
        ordering = ["-criado_em"]
        indexes = [models.Index(fields=["status", "-criado_em"])]

    def __str__(self):
        return f"Pedido {self.numero}"

    def save(self, *args, **kwargs):
        if not self.numero:
            self.numero = self._gerar_numero()
        super().save(*args, **kwargs)

    @staticmethod
    def _gerar_numero() -> str:
        agora = timezone.localtime()
        prefixo = agora.strftime("%y%m")
        ultimo = (
            Pedido.objects.filter(numero__startswith=prefixo)
            .order_by("-numero")
            .values_list("numero", flat=True)
            .first()
        )
        sequencial = int(ultimo[len(prefixo):]) + 1 if ultimo else 1
        return f"{prefixo}{sequencial:04d}"

    def get_absolute_url(self):
        return reverse("pedidos:detalhe", kwargs={"numero": self.numero})

    @property
    def etapas(self):
        """Linha do tempo do acompanhamento (seção 9 da especificação)."""
        ordem = [
            self.Status.RECEBIDO,
            self.Status.EM_PRODUCAO,
            self.Status.EM_ACABAMENTO,
            self.Status.ENVIADO,
            self.Status.ENTREGUE,
        ]
        if self.status == self.Status.CANCELADO:
            atual = -1
        else:
            atual = ordem.index(self.status) if self.status in ordem else 0
        return [
            {
                "status": status,
                "rotulo": self.Status(status).label,
                "concluida": indice <= atual,
                "atual": indice == atual,
            }
            for indice, status in enumerate(ordem)
        ]

    @property
    def previsao_entrega(self):
        envio = settings.LOJA.get("prazo_envio_dias", 5)
        return self.criado_em + timedelta(days=self.prazo_producao_dias + envio)

    def registrar_status(self, novo_status: str, observacao: str = "", por=None):
        """Muda o status e grava no histórico."""
        self.status = novo_status
        self.save(update_fields=["status", "atualizado_em"])
        HistoricoStatus.objects.create(
            pedido=self, status=novo_status, observacao=observacao, registrado_por=por
        )


class PedidoItem(models.Model):
    """
    Snapshot imutável da peça comprada.

    Alterações posteriores em `Produto` ou `Cor` não podem mexer em pedidos já
    fechados — por isso nome, preço e configuração ficam gravados aqui.
    """

    pedido = models.ForeignKey(
        Pedido, verbose_name="pedido", on_delete=models.CASCADE, related_name="itens"
    )
    produto = models.ForeignKey(
        Produto,
        verbose_name="produto",
        on_delete=models.PROTECT,
        related_name="itens_pedido",
    )
    produto_nome = models.CharField("nome na época da compra", max_length=140)
    configuracao_json = models.JSONField("personalização", default=dict, blank=True)
    preco_unitario = models.DecimalField("preço unitário", max_digits=9, decimal_places=2)
    quantidade = models.PositiveIntegerField("quantidade", default=1)
    prazo_producao_dias = models.PositiveIntegerField("prazo de produção (dias)", default=0)

    class Meta:
        verbose_name = "item do pedido"
        verbose_name_plural = "itens do pedido"
        ordering = ["id"]

    def __str__(self):
        return f"{self.quantidade}× {self.produto_nome}"

    @property
    def total(self) -> Decimal:
        return (self.preco_unitario * self.quantidade).quantize(Decimal("0.01"))

    @property
    def resumo(self) -> str:
        from personalizacao.services import resumo_legivel

        return resumo_legivel(self.configuracao_json)

    @property
    def partes_configuradas(self):
        return [
            p for p in self.configuracao_json.get("partes", []) if p.get("incluido")
        ]


class HistoricoStatus(models.Model):
    pedido = models.ForeignKey(
        Pedido, verbose_name="pedido", on_delete=models.CASCADE, related_name="historico"
    )
    status = models.CharField("status", max_length=20, choices=Pedido.Status.choices)
    observacao = models.CharField("observação", max_length=200, blank=True)
    registrado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="registrado por",
        on_delete=models.SET_NULL,
        related_name="mudancas_de_status",
        null=True,
        blank=True,
    )
    criado_em = models.DateTimeField("criado em", auto_now_add=True)

    class Meta:
        verbose_name = "mudança de status"
        verbose_name_plural = "histórico de status"
        ordering = ["-criado_em"]

    def __str__(self):
        return f"{self.pedido.numero} → {self.get_status_display()}"
