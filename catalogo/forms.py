"""Formulários do catálogo."""

from django import forms
from django.conf import settings
from django.core.mail import send_mail

from contas.forms import CLASSE_INPUT, MixinEstilo

from .models import Avaliacao


class AvaliacaoForm(MixinEstilo, forms.ModelForm):
    class Meta:
        model = Avaliacao
        fields = ["nota", "comentario", "foto", "autoriza_exibir_foto"]
        widgets = {
            "comentario": forms.Textarea(
                attrs={
                    "rows": 4,
                    "placeholder": "Conta pra gente como ficou a sua peça 💜",
                }
            ),
        }
        labels = {
            "nota": "Sua nota",
            "comentario": "Comentário",
            "foto": "Foto da sua peça (opcional)",
            "autoriza_exibir_foto": "Pode exibir minha foto como inspiração para outras pessoas",
        }


class ContatoForm(MixinEstilo, forms.Form):
    nome = forms.CharField(label="Seu nome", max_length=80)
    email = forms.EmailField(label="Seu e-mail")
    assunto = forms.ChoiceField(
        label="Assunto",
        choices=[
            ("duvida", "Dúvida sobre uma peça"),
            ("encomenda", "Encomenda personalizada"),
            ("pedido", "Acompanhar um pedido"),
            ("outro", "Outro assunto"),
        ],
    )
    mensagem = forms.CharField(
        label="Mensagem",
        widget=forms.Textarea(attrs={"rows": 5, "class": CLASSE_INPUT}),
    )

    def enviar(self):
        dados = self.cleaned_data
        send_mail(
            subject=f"[{settings.LOJA['nome']}] {dados['assunto']} — {dados['nome']}",
            message=(
                f"De: {dados['nome']} <{dados['email']}>\n"
                f"Assunto: {dados['assunto']}\n\n{dados['mensagem']}"
            ),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[settings.LOJA["email"]],
            fail_silently=True,
        )
