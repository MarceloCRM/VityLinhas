"""Catálogo: categorias, produtos, imagens, avaliações e favoritos."""

from decimal import Decimal

from django.conf import settings
from django.db import models
from django.db.models import Avg, Count
from django.urls import reverse
from django.utils.text import slugify


class Categoria(models.Model):
    nome = models.CharField("nome", max_length=80, unique=True)
    slug = models.SlugField("slug", max_length=90, unique=True, blank=True)
    descricao = models.TextField("descrição", blank=True)
    emoji = models.CharField(
        "emoji", max_length=8, blank=True, help_text="Ícone fofo exibido nos cards."
    )
    imagem = models.ImageField(
        "imagem", upload_to="categorias/", blank=True, null=True
    )
    ordem = models.PositiveIntegerField("ordem", default=0)
    ativa = models.BooleanField("ativa", default=True)

    class Meta:
        verbose_name = "categoria"
        verbose_name_plural = "categorias"
        ordering = ["ordem", "nome"]

    def __str__(self):
        return self.nome

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.nome)[:90]
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("catalogo:categoria", kwargs={"slug": self.slug})


class ProdutoQuerySet(models.QuerySet):
    def ativos(self):
        return self.filter(ativo=True)

    def com_avaliacoes(self):
        return self.annotate(
            nota_media=Avg("avaliacoes__nota", filter=models.Q(avaliacoes__aprovada=True)),
            total_avaliacoes=Count(
                "avaliacoes", filter=models.Q(avaliacoes__aprovada=True)
            ),
        )

    def para_vitrine(self):
        return (
            self.ativos()
            .select_related("categoria")
            .com_avaliacoes()
        )


class Produto(models.Model):
    """Peça de crochê do catálogo — personalizável ou de pronta entrega."""

    nome = models.CharField("nome", max_length=140)
    slug = models.SlugField("slug", max_length=160, unique=True, blank=True)
    categoria = models.ForeignKey(
        Categoria,
        verbose_name="categoria",
        on_delete=models.PROTECT,
        related_name="produtos",
    )
    descricao_curta = models.CharField(
        "descrição curta", max_length=180, blank=True,
        help_text="Frase de vitrine, aparece nos cards.",
    )
    descricao = models.TextField("descrição")
    preco_base = models.DecimalField("preço-base", max_digits=9, decimal_places=2)
    preco_promocional = models.DecimalField(
        "preço promocional", max_digits=9, decimal_places=2, null=True, blank=True
    )
    prazo_base_dias = models.PositiveIntegerField("prazo-base de produção (dias)", default=10)

    modelo_3d = models.FileField(
        "modelo 3D (.glb)",
        upload_to="modelos3d/",
        blank=True,
        null=True,
        help_text="Arquivo .glb/.gltf otimizado para web.",
    )
    imagem_principal = models.ImageField(
        "imagem principal", upload_to="produtos/", blank=True, null=True
    )

    personalizavel = models.BooleanField("personalizável", default=True)
    pronta_entrega = models.BooleanField("pronta entrega", default=False)
    permite_observacao = models.BooleanField(
        "permite bordado/observação", default=False,
        help_text="Libera o campo de nome/observação na personalização.",
    )
    acrescimo_observacao = models.DecimalField(
        "acréscimo do bordado", max_digits=9, decimal_places=2, default=Decimal("0.00")
    )
    dias_observacao = models.PositiveIntegerField(
        "dias extras do bordado", default=0
    )

    ativo = models.BooleanField("ativo", default=True)
    destaque = models.BooleanField("destaque na home", default=False)
    vendidos = models.PositiveIntegerField("unidades vendidas", default=0)

    meta_titulo = models.CharField("título SEO", max_length=70, blank=True)
    meta_descricao = models.CharField("meta descrição SEO", max_length=160, blank=True)

    criado_em = models.DateTimeField("criado em", auto_now_add=True)
    atualizado_em = models.DateTimeField("atualizado em", auto_now=True)

    objects = ProdutoQuerySet.as_manager()

    class Meta:
        verbose_name = "produto"
        verbose_name_plural = "produtos"
        ordering = ["-destaque", "-criado_em"]
        indexes = [
            models.Index(fields=["ativo", "categoria"]),
            models.Index(fields=["slug"]),
        ]

    def __str__(self):
        return self.nome

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.nome)[:150]
            slug = base
            contador = 2
            while Produto.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f"{base}-{contador}"
                contador += 1
            self.slug = slug
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("catalogo:produto", kwargs={"slug": self.slug})

    @property
    def preco_vigente(self) -> Decimal:
        """Preço-base considerando promoção ativa."""
        if self.preco_promocional and self.preco_promocional < self.preco_base:
            return self.preco_promocional
        return self.preco_base

    @property
    def em_promocao(self) -> bool:
        return bool(self.preco_promocional and self.preco_promocional < self.preco_base)

    @property
    def tem_3d(self) -> bool:
        return bool(self.personalizavel and self.modelo_3d)

    @property
    def desconto_percentual(self) -> int:
        if not self.em_promocao:
            return 0
        return int(round((1 - self.preco_promocional / self.preco_base) * 100))

    def nota_media_calculada(self):
        return (
            self.avaliacoes.filter(aprovada=True).aggregate(m=Avg("nota"))["m"] or 0
        )

    def galeria(self):
        """Imagens do produto, começando pela principal."""
        return list(self.imagens.all())


class ImagemProduto(models.Model):
    produto = models.ForeignKey(
        Produto, verbose_name="produto", on_delete=models.CASCADE, related_name="imagens"
    )
    imagem = models.ImageField("imagem", upload_to="produtos/")
    legenda = models.CharField("legenda", max_length=120, blank=True)
    ordem = models.PositiveIntegerField("ordem", default=0)

    class Meta:
        verbose_name = "imagem do produto"
        verbose_name_plural = "imagens do produto"
        ordering = ["ordem", "id"]

    def __str__(self):
        return self.legenda or f"Imagem de {self.produto.nome}"


class Avaliacao(models.Model):
    produto = models.ForeignKey(
        Produto, verbose_name="produto", on_delete=models.CASCADE, related_name="avaliacoes"
    )
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="usuário",
        on_delete=models.CASCADE,
        related_name="avaliacoes",
    )
    nota = models.PositiveSmallIntegerField(
        "nota", choices=[(n, "⭐" * n) for n in range(1, 6)]
    )
    comentario = models.TextField("comentário", blank=True)
    foto = models.ImageField("foto do cliente", upload_to="avaliacoes/", blank=True, null=True)
    autoriza_exibir_foto = models.BooleanField(
        "autoriza exibir a foto como inspiração", default=True
    )
    aprovada = models.BooleanField("aprovada", default=True)
    criado_em = models.DateTimeField("criado em", auto_now_add=True)

    class Meta:
        verbose_name = "avaliação"
        verbose_name_plural = "avaliações"
        ordering = ["-criado_em"]
        constraints = [
            models.UniqueConstraint(
                fields=["produto", "usuario"], name="avaliacao_unica_por_cliente"
            )
        ]

    def __str__(self):
        return f"{self.produto} — {self.nota}⭐"


class Favorito(models.Model):
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="usuário",
        on_delete=models.CASCADE,
        related_name="favoritos",
    )
    produto = models.ForeignKey(
        Produto, verbose_name="produto", on_delete=models.CASCADE, related_name="favoritado_por"
    )
    criado_em = models.DateTimeField("criado em", auto_now_add=True)

    class Meta:
        verbose_name = "favorito"
        verbose_name_plural = "favoritos"
        ordering = ["-criado_em"]
        constraints = [
            models.UniqueConstraint(fields=["usuario", "produto"], name="favorito_unico")
        ]

    def __str__(self):
        return f"{self.usuario} ♥ {self.produto}"


class Depoimento(models.Model):
    """Depoimento exibido na home."""

    nome = models.CharField("nome", max_length=80)
    cidade = models.CharField("cidade", max_length=80, blank=True)
    texto = models.TextField("depoimento")
    nota = models.PositiveSmallIntegerField("nota", default=5)
    foto = models.ImageField("foto", upload_to="depoimentos/", blank=True, null=True)
    ativo = models.BooleanField("ativo", default=True)
    ordem = models.PositiveIntegerField("ordem", default=0)

    class Meta:
        verbose_name = "depoimento"
        verbose_name_plural = "depoimentos"
        ordering = ["ordem", "-id"]

    def __str__(self):
        return f"{self.nome} — {self.nota}⭐"
