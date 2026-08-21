"""Personalização: cores, partes do modelo 3D, tamanhos e configurações salvas."""

import secrets
from decimal import Decimal

from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils.text import slugify

from catalogo.models import Produto


class Cor(models.Model):
    """Cor/fio disponível no ateliê."""

    class Textura(models.TextChoices):
        LISO = "liso", "Fio liso (algodão)"
        PELUDO = "peludo", "Fio peludo (pelúcia)"
        METALIZADO = "metalizado", "Fio metalizado"
        MESCLADO = "mesclado", "Fio mesclado"
        BRILHO = "brilho", "Fio com brilho"

    nome = models.CharField("nome", max_length=60, unique=True)
    slug = models.SlugField("slug", max_length=70, unique=True, blank=True)
    hex = models.CharField(
        "cor (hex)", max_length=7, help_text="Formato #RRGGBB — usado no visualizador 3D."
    )
    textura = models.CharField(
        "textura", max_length=20, choices=Textura.choices, default=Textura.LISO
    )
    custo_adicional = models.DecimalField(
        "custo adicional", max_digits=9, decimal_places=2, default=Decimal("0.00")
    )
    dias_adicionais = models.PositiveIntegerField("dias adicionais de produção", default=0)
    imagem_amostra = models.ImageField(
        "amostra do fio", upload_to="cores/", blank=True, null=True
    )
    estoque_novelos = models.PositiveIntegerField("novelos em estoque", default=0)
    estoque_minimo = models.PositiveIntegerField("estoque mínimo", default=2)
    ativa = models.BooleanField("ativa", default=True)
    ordem = models.PositiveIntegerField("ordem", default=0)

    class Meta:
        verbose_name = "cor / fio"
        verbose_name_plural = "cores / fios"
        ordering = ["ordem", "nome"]

    def __str__(self):
        return f"{self.nome} ({self.get_textura_display()})"

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.nome)[:70]
        if self.hex and not self.hex.startswith("#"):
            self.hex = f"#{self.hex}"
        super().save(*args, **kwargs)

    @property
    def estoque_baixo(self) -> bool:
        return self.estoque_novelos <= self.estoque_minimo

    @property
    def brilho_material(self) -> float:
        """Rugosidade sugerida ao Three.js conforme a textura do fio."""
        return {
            self.Textura.LISO: 0.85,
            self.Textura.PELUDO: 1.0,
            self.Textura.METALIZADO: 0.25,
            self.Textura.BRILHO: 0.45,
            self.Textura.MESCLADO: 0.8,
        }.get(self.textura, 0.85)


class ParteProduto(models.Model):
    """Parte personalizável de um produto — corresponde a um mesh do modelo 3D."""

    produto = models.ForeignKey(
        Produto, verbose_name="produto", on_delete=models.CASCADE, related_name="partes"
    )
    nome_parte = models.CharField("nome da parte", max_length=60)
    mesh_id_no_modelo = models.CharField(
        "mesh no modelo 3D",
        max_length=80,
        help_text="Nome exato do mesh/material dentro do arquivo .glb (ex.: corpo, orelhas).",
    )
    descricao = models.CharField("dica para o cliente", max_length=140, blank=True)
    obrigatoria = models.BooleanField("obrigatória", default=True)
    permite_remover = models.BooleanField(
        "pode ser removida", default=False,
        help_text="Ex.: o laço pode ser retirado da peça.",
    )
    cores = models.ManyToManyField(
        Cor,
        verbose_name="cores disponíveis",
        through="ParteCorDisponivel",
        related_name="partes",
    )
    ordem = models.PositiveIntegerField("ordem", default=0)

    class Meta:
        verbose_name = "parte personalizável"
        verbose_name_plural = "partes personalizáveis"
        ordering = ["ordem", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["produto", "mesh_id_no_modelo"], name="mesh_unico_por_produto"
            )
        ]

    def __str__(self):
        return f"{self.produto.nome} — {self.nome_parte}"

    def cores_disponiveis(self):
        return (
            ParteCorDisponivel.objects.filter(parte=self, cor__ativa=True)
            .select_related("cor")
            .order_by("ordem", "cor__ordem", "cor__nome")
        )


class ParteCorDisponivel(models.Model):
    """Relação N:N entre parte e cor, com acréscimo próprio (regra de combinação)."""

    parte = models.ForeignKey(
        ParteProduto,
        verbose_name="parte",
        on_delete=models.CASCADE,
        related_name="cores_permitidas",
    )
    cor = models.ForeignKey(
        Cor, verbose_name="cor", on_delete=models.CASCADE, related_name="disponibilidades"
    )
    acrescimo_extra = models.DecimalField(
        "acréscimo específico", max_digits=9, decimal_places=2, default=Decimal("0.00")
    )
    padrao = models.BooleanField("cor padrão da parte", default=False)
    ordem = models.PositiveIntegerField("ordem", default=0)

    class Meta:
        verbose_name = "cor disponível na parte"
        verbose_name_plural = "cores disponíveis na parte"
        ordering = ["ordem", "id"]
        constraints = [
            models.UniqueConstraint(fields=["parte", "cor"], name="cor_unica_por_parte")
        ]

    def __str__(self):
        return f"{self.parte.nome_parte} · {self.cor.nome}"

    @property
    def custo_total(self) -> Decimal:
        return self.cor.custo_adicional + self.acrescimo_extra


class VariacaoTamanho(models.Model):
    produto = models.ForeignKey(
        Produto, verbose_name="produto", on_delete=models.CASCADE, related_name="tamanhos"
    )
    tamanho = models.CharField("tamanho", max_length=30)
    descricao = models.CharField(
        "medidas", max_length=120, blank=True, help_text="Ex.: 18 cm de altura"
    )
    fator_escala = models.DecimalField(
        "fator de escala no 3D", max_digits=4, decimal_places=2, default=Decimal("1.00")
    )
    acrescimo_preco = models.DecimalField(
        "acréscimo de preço", max_digits=9, decimal_places=2, default=Decimal("0.00")
    )
    acrescimo_dias = models.PositiveIntegerField("dias adicionais", default=0)
    padrao = models.BooleanField("tamanho padrão", default=False)
    ordem = models.PositiveIntegerField("ordem", default=0)

    class Meta:
        verbose_name = "variação de tamanho"
        verbose_name_plural = "variações de tamanho"
        ordering = ["ordem", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["produto", "tamanho"], name="tamanho_unico_por_produto"
            )
        ]

    def __str__(self):
        return f"{self.produto.nome} — {self.tamanho}"


class PersonalizacaoSalva(models.Model):
    """Combinação salva pelo cliente para retomar ou compartilhar depois."""

    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="usuário",
        on_delete=models.CASCADE,
        related_name="personalizacoes",
        null=True,
        blank=True,
    )
    produto = models.ForeignKey(
        Produto,
        verbose_name="produto",
        on_delete=models.CASCADE,
        related_name="personalizacoes_salvas",
    )
    nome = models.CharField(
        "apelido da personalização", max_length=80, blank=True,
        help_text="Ex.: Coelhinho da Alice",
    )
    configuracao_json = models.JSONField("configuração", default=dict)
    preco_calculado = models.DecimalField(
        "preço calculado", max_digits=9, decimal_places=2, default=Decimal("0.00")
    )
    prazo_estimado_dias = models.PositiveIntegerField("prazo estimado (dias)", default=0)
    codigo = models.CharField(
        "código de compartilhamento", max_length=12, unique=True, blank=True
    )
    criado_em = models.DateTimeField("criado em", auto_now_add=True)

    class Meta:
        verbose_name = "personalização salva"
        verbose_name_plural = "personalizações salvas"
        ordering = ["-criado_em"]

    def __str__(self):
        return self.nome or f"Personalização #{self.pk} de {self.produto.nome}"

    def save(self, *args, **kwargs):
        if not self.codigo:
            self.codigo = self._gerar_codigo()
        super().save(*args, **kwargs)

    @staticmethod
    def _gerar_codigo():
        while True:
            codigo = secrets.token_urlsafe(6)[:10]
            if not PersonalizacaoSalva.objects.filter(codigo=codigo).exists():
                return codigo

    def get_absolute_url(self):
        return reverse("personalizacao:compartilhada", kwargs={"codigo": self.codigo})

    def resumo_cores(self):
        return ", ".join(
            f"{p.get('parte')}: {p.get('cor')}"
            for p in self.configuracao_json.get("partes", [])
            if p.get("incluido", True)
        )
