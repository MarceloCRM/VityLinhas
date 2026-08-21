"""Usuário e endereços do ateliê."""

from django.contrib.auth.models import AbstractUser
from django.db import models


class Usuario(AbstractUser):
    """Usuário do site — estende o AbstractUser nativo do Django."""

    class Tipo(models.TextChoices):
        CLIENTE = "cliente", "Cliente"
        ADMIN = "admin", "Administração"
        PRODUCAO = "producao", "Produção"
        ATENDIMENTO = "atendimento", "Atendimento"

    email = models.EmailField("e-mail", unique=True)
    telefone = models.CharField("telefone", max_length=20, blank=True)
    tipo = models.CharField(
        "tipo de usuário", max_length=20, choices=Tipo.choices, default=Tipo.CLIENTE
    )
    aceita_novidades = models.BooleanField("aceita receber novidades", default=True)
    criado_em = models.DateTimeField("criado em", auto_now_add=True)

    USERNAME_FIELD = "username"
    REQUIRED_FIELDS = ["email"]

    class Meta:
        verbose_name = "usuário"
        verbose_name_plural = "usuários"
        ordering = ["-criado_em"]

    def __str__(self):
        return self.get_full_name() or self.username

    @property
    def primeiro_nome(self):
        return self.first_name or self.username

    def endereco_principal(self):
        return (
            self.enderecos.filter(principal=True).first()
            or self.enderecos.first()
        )


class Endereco(models.Model):
    """Endereço de entrega de um cliente."""

    ESTADOS = [
        ("AC", "Acre"), ("AL", "Alagoas"), ("AP", "Amapá"), ("AM", "Amazonas"),
        ("BA", "Bahia"), ("CE", "Ceará"), ("DF", "Distrito Federal"),
        ("ES", "Espírito Santo"), ("GO", "Goiás"), ("MA", "Maranhão"),
        ("MT", "Mato Grosso"), ("MS", "Mato Grosso do Sul"), ("MG", "Minas Gerais"),
        ("PA", "Pará"), ("PB", "Paraíba"), ("PR", "Paraná"), ("PE", "Pernambuco"),
        ("PI", "Piauí"), ("RJ", "Rio de Janeiro"), ("RN", "Rio Grande do Norte"),
        ("RS", "Rio Grande do Sul"), ("RO", "Rondônia"), ("RR", "Roraima"),
        ("SC", "Santa Catarina"), ("SP", "São Paulo"), ("SE", "Sergipe"),
        ("TO", "Tocantins"),
    ]

    usuario = models.ForeignKey(
        Usuario,
        verbose_name="usuário",
        on_delete=models.CASCADE,
        related_name="enderecos",
    )
    apelido = models.CharField(
        "apelido", max_length=40, blank=True, help_text="Ex.: Casa, Trabalho"
    )
    destinatario = models.CharField("destinatário", max_length=120)
    cep = models.CharField("CEP", max_length=9)
    rua = models.CharField("rua", max_length=160)
    numero = models.CharField("número", max_length=20)
    complemento = models.CharField("complemento", max_length=80, blank=True)
    bairro = models.CharField("bairro", max_length=80)
    cidade = models.CharField("cidade", max_length=80)
    estado = models.CharField("estado", max_length=2, choices=ESTADOS)
    referencia = models.CharField("ponto de referência", max_length=160, blank=True)
    principal = models.BooleanField("endereço principal", default=False)
    criado_em = models.DateTimeField("criado em", auto_now_add=True)

    class Meta:
        verbose_name = "endereço"
        verbose_name_plural = "endereços"
        ordering = ["-principal", "-criado_em"]

    def __str__(self):
        return f"{self.rua}, {self.numero} — {self.cidade}/{self.estado}"

    def linha_completa(self):
        partes = [f"{self.rua}, {self.numero}"]
        if self.complemento:
            partes.append(self.complemento)
        partes.append(f"{self.bairro} — {self.cidade}/{self.estado}")
        partes.append(f"CEP {self.cep}")
        return " · ".join(partes)

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if self.principal:
            Endereco.objects.filter(usuario=self.usuario).exclude(pk=self.pk).update(
                principal=False
            )
