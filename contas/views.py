"""Views de conta do cliente."""

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.views import LoginView, LogoutView
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.views.generic import CreateView, DeleteView, ListView, UpdateView

from catalogo.models import Favorito
from pedidos.models import Pedido
from personalizacao.models import PersonalizacaoSalva

from .forms import CadastroForm, EnderecoForm, EntrarForm, PerfilForm
from .models import Endereco


class EntrarView(LoginView):
    template_name = "contas/entrar.html"
    authentication_form = EntrarForm
    redirect_authenticated_user = True

    def form_valid(self, form):
        resposta = super().form_valid(form)
        messages.success(
            self.request, f"Que bom te ver, {self.request.user.primeiro_nome}! 💜"
        )
        return resposta


class SairView(LogoutView):
    next_page = reverse_lazy("catalogo:home")


class CadastroView(CreateView):
    form_class = CadastroForm
    template_name = "contas/cadastro.html"
    success_url = reverse_lazy("contas:painel")

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            return redirect("contas:painel")
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        resposta = super().form_valid(form)
        login(
            self.request,
            self.object,
            backend="contas.backends.UsuarioOuEmailBackend",
        )
        messages.success(
            self.request,
            "Conta criada com carinho! Agora é só escolher as corzinhas 🧶",
        )
        return resposta


@login_required
def painel(request):
    """Resumo da conta: últimos pedidos, personalizações e favoritos."""
    contexto = {
        "pedidos": (
            Pedido.objects.filter(usuario=request.user)
            .prefetch_related("itens")
            .order_by("-criado_em")[:4]
        ),
        "personalizacoes": (
            PersonalizacaoSalva.objects.filter(usuario=request.user)
            .select_related("produto")
            .order_by("-criado_em")[:4]
        ),
        "favoritos": (
            Favorito.objects.filter(usuario=request.user)
            .select_related("produto")
            .order_by("-criado_em")[:4]
        ),
        "total_pedidos": Pedido.objects.filter(usuario=request.user).count(),
    }
    return render(request, "contas/painel.html", contexto)


@login_required
def perfil(request):
    form = PerfilForm(request.POST or None, instance=request.user)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Seus dados foram atualizados.")
        return redirect("contas:perfil")
    return render(request, "contas/perfil.html", {"form": form})


class EnderecoListView(LoginRequiredMixin, ListView):
    model = Endereco
    template_name = "contas/enderecos.html"
    context_object_name = "enderecos"

    def get_queryset(self):
        return Endereco.objects.filter(usuario=self.request.user)


class EnderecoCreateView(LoginRequiredMixin, CreateView):
    model = Endereco
    form_class = EnderecoForm
    template_name = "contas/endereco_form.html"
    success_url = reverse_lazy("contas:enderecos")

    def get_initial(self):
        return {"destinatario": self.request.user.get_full_name()}

    def form_valid(self, form):
        form.instance.usuario = self.request.user
        if not Endereco.objects.filter(usuario=self.request.user).exists():
            form.instance.principal = True
        messages.success(self.request, "Endereço salvo!")
        return super().form_valid(form)


class EnderecoUpdateView(LoginRequiredMixin, UpdateView):
    model = Endereco
    form_class = EnderecoForm
    template_name = "contas/endereco_form.html"
    success_url = reverse_lazy("contas:enderecos")

    def get_queryset(self):
        return Endereco.objects.filter(usuario=self.request.user)

    def form_valid(self, form):
        messages.success(self.request, "Endereço atualizado.")
        return super().form_valid(form)


class EnderecoDeleteView(LoginRequiredMixin, DeleteView):
    model = Endereco
    template_name = "contas/endereco_confirmar_exclusao.html"
    success_url = reverse_lazy("contas:enderecos")

    def get_queryset(self):
        return Endereco.objects.filter(usuario=self.request.user)


@login_required
def definir_endereco_principal(request, pk):
    endereco = get_object_or_404(Endereco, pk=pk, usuario=request.user)
    endereco.principal = True
    endereco.save()
    messages.success(request, "Endereço principal atualizado.")
    return redirect("contas:enderecos")


@login_required
def favoritos(request):
    lista = (
        Favorito.objects.filter(usuario=request.user)
        .select_related("produto", "produto__categoria")
        .order_by("-criado_em")
    )
    return render(request, "contas/favoritos.html", {"favoritos": lista})
