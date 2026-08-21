"""Formulários de conta, cadastro e endereço."""

from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm

from .models import Endereco, Usuario

CLASSE_INPUT = (
    "w-full rounded-2xl border border-lavanda bg-white px-4 py-3 text-texto "
    "placeholder-texto-suave/70 shadow-fofo-suave transition "
    "focus:border-lilas focus:outline-none focus:ring-4 focus:ring-lilas/25"
)


class MixinEstilo:
    """Aplica as classes Tailwind do design system em todos os widgets."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for campo in self.fields.values():
            widget = campo.widget
            if isinstance(widget, forms.CheckboxInput):
                widget.attrs.setdefault(
                    "class",
                    "h-5 w-5 rounded-lg border-lavanda accent-lilas-escuro "
                    "focus:ring-lilas/40",
                )
            elif isinstance(widget, forms.Select):
                widget.attrs.setdefault("class", CLASSE_INPUT + " appearance-none")
            else:
                widget.attrs.setdefault("class", CLASSE_INPUT)


class CadastroForm(MixinEstilo, UserCreationForm):
    first_name = forms.CharField(label="Nome", max_length=60)
    last_name = forms.CharField(label="Sobrenome", max_length=60, required=False)
    email = forms.EmailField(label="E-mail")
    telefone = forms.CharField(label="WhatsApp", max_length=20, required=False)
    aceita_novidades = forms.BooleanField(
        label="Quero receber novidades e lançamentos do ateliê 💜", required=False,
        initial=True,
    )

    class Meta:
        model = Usuario
        fields = [
            "first_name",
            "last_name",
            "username",
            "email",
            "telefone",
            "aceita_novidades",
        ]
        labels = {"username": "Nome de usuário"}

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if Usuario.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("Já existe uma conta com esse e-mail.")
        return email

    def save(self, commit=True):
        usuario = super().save(commit=False)
        usuario.email = self.cleaned_data["email"]
        usuario.tipo = Usuario.Tipo.CLIENTE
        if commit:
            usuario.save()
        return usuario


class EntrarForm(MixinEstilo, AuthenticationForm):
    username = forms.CharField(label="Usuário ou e-mail")


class PerfilForm(MixinEstilo, forms.ModelForm):
    class Meta:
        model = Usuario
        fields = ["first_name", "last_name", "email", "telefone", "aceita_novidades"]
        labels = {"first_name": "Nome", "last_name": "Sobrenome"}

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        existe = (
            Usuario.objects.filter(email__iexact=email)
            .exclude(pk=self.instance.pk)
            .exists()
        )
        if existe:
            raise forms.ValidationError("Esse e-mail já está em uso.")
        return email


class EnderecoForm(MixinEstilo, forms.ModelForm):
    class Meta:
        model = Endereco
        fields = [
            "apelido",
            "destinatario",
            "cep",
            "rua",
            "numero",
            "complemento",
            "bairro",
            "cidade",
            "estado",
            "referencia",
            "principal",
        ]

    def clean_cep(self):
        cep = "".join(c for c in self.cleaned_data["cep"] if c.isdigit())
        if len(cep) != 8:
            raise forms.ValidationError("Informe um CEP com 8 dígitos.")
        return f"{cep[:5]}-{cep[5:]}"
