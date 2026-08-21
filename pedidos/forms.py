"""Formulários de carrinho e checkout."""

from django import forms

from contas.forms import CLASSE_INPUT, EnderecoForm, MixinEstilo
from contas.models import Endereco

from .models import Pedido


class CupomForm(MixinEstilo, forms.Form):
    codigo = forms.CharField(
        label="Cupom de desconto",
        max_length=30,
        widget=forms.TextInput(attrs={"placeholder": "Digite seu cupom"}),
    )

    def clean_codigo(self):
        return self.cleaned_data["codigo"].strip().upper()


class CheckoutForm(MixinEstilo, forms.Form):
    """Escolha do endereço (existente ou novo) e da forma de pagamento."""

    endereco = forms.ModelChoiceField(
        label="Endereço de entrega",
        queryset=Endereco.objects.none(),
        required=False,
        empty_label=None,
        widget=forms.RadioSelect,
    )
    forma_pagamento = forms.ChoiceField(
        label="Forma de pagamento",
        choices=Pedido.FormaPagamento.choices,
        widget=forms.RadioSelect,
    )
    parcelas = forms.ChoiceField(
        label="Parcelas",
        choices=[(n, f"{n}x sem juros" if n > 1 else "À vista") for n in range(1, 7)],
        required=False,
    )
    observacoes = forms.CharField(
        label="Alguma observação para o ateliê?",
        required=False,
        widget=forms.Textarea(attrs={"rows": 3, "class": CLASSE_INPUT}),
    )
    aceita_termos = forms.BooleanField(
        label="Li e aceito os termos de uso e a política de trocas."
    )

    def __init__(self, *args, usuario=None, **kwargs):
        self.usuario = usuario
        super().__init__(*args, **kwargs)

        enderecos = Endereco.objects.filter(usuario=usuario) if usuario else Endereco.objects.none()
        self.fields["endereco"].queryset = enderecos

        principal = enderecos.filter(principal=True).first() or enderecos.first()
        if principal and not self.is_bound:
            self.fields["endereco"].initial = principal.pk

        # Endereço novo, digitado no próprio checkout.
        self.form_endereco = EnderecoForm(
            self.data if self.is_bound else None, prefix="novo"
        )
        self.fields["endereco"].required = False

    def clean(self):
        dados = super().clean()
        if dados.get("endereco"):
            return dados

        if self._endereco_preenchido() and self.form_endereco.is_valid():
            return dados

        if self._endereco_preenchido():
            self.add_error(None, "Confira os dados do novo endereço.")
        else:
            self.add_error("endereco", "Escolha ou cadastre um endereço de entrega.")
        return dados

    def _endereco_preenchido(self) -> bool:
        return bool(self.data.get("novo-cep") or self.data.get("novo-rua"))

    def endereco_escolhido(self) -> Endereco:
        """Devolve o endereço selecionado, criando-o se veio do formulário novo."""
        if self.cleaned_data.get("endereco"):
            return self.cleaned_data["endereco"]

        endereco = self.form_endereco.save(commit=False)
        endereco.usuario = self.usuario
        if not Endereco.objects.filter(usuario=self.usuario).exists():
            endereco.principal = True
        endereco.save()
        return endereco
