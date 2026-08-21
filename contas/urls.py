"""URLs da área de conta."""

from django.contrib.auth import views as auth_views
from django.urls import path, reverse_lazy

from . import views

app_name = "contas"

urlpatterns = [
    path("entrar/", views.EntrarView.as_view(), name="entrar"),
    path("sair/", views.SairView.as_view(), name="sair"),
    path("cadastro/", views.CadastroView.as_view(), name="cadastro"),
    path("", views.painel, name="painel"),
    path("perfil/", views.perfil, name="perfil"),
    path("favoritos/", views.favoritos, name="favoritos"),
    # Endereços
    path("enderecos/", views.EnderecoListView.as_view(), name="enderecos"),
    path("enderecos/novo/", views.EnderecoCreateView.as_view(), name="endereco_novo"),
    path(
        "enderecos/<int:pk>/editar/",
        views.EnderecoUpdateView.as_view(),
        name="endereco_editar",
    ),
    path(
        "enderecos/<int:pk>/excluir/",
        views.EnderecoDeleteView.as_view(),
        name="endereco_excluir",
    ),
    path(
        "enderecos/<int:pk>/principal/",
        views.definir_endereco_principal,
        name="endereco_principal",
    ),
    # Senha — views nativas do django.contrib.auth
    path(
        "senha/alterar/",
        auth_views.PasswordChangeView.as_view(
            template_name="contas/senha_alterar.html",
            success_url=reverse_lazy("contas:senha_alterada"),
        ),
        name="senha_alterar",
    ),
    path(
        "senha/alterada/",
        auth_views.PasswordChangeDoneView.as_view(
            template_name="contas/senha_alterada.html"
        ),
        name="senha_alterada",
    ),
    path(
        "senha/recuperar/",
        auth_views.PasswordResetView.as_view(
            template_name="contas/senha_recuperar.html",
            email_template_name="contas/email/senha_recuperar.txt",
            subject_template_name="contas/email/senha_recuperar_assunto.txt",
            success_url=reverse_lazy("contas:senha_recuperar_enviado"),
        ),
        name="senha_recuperar",
    ),
    path(
        "senha/recuperar/enviado/",
        auth_views.PasswordResetDoneView.as_view(
            template_name="contas/senha_recuperar_enviado.html"
        ),
        name="senha_recuperar_enviado",
    ),
    path(
        "senha/nova/<uidb64>/<token>/",
        auth_views.PasswordResetConfirmView.as_view(
            template_name="contas/senha_nova.html",
            success_url=reverse_lazy("contas:senha_redefinida"),
        ),
        name="password_reset_confirm",
    ),
    path(
        "senha/redefinida/",
        auth_views.PasswordResetCompleteView.as_view(
            template_name="contas/senha_redefinida.html"
        ),
        name="senha_redefinida",
    ),
]
