"""Backend de autenticação que aceita usuário ou e-mail."""

from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend
from django.db.models import Q


class UsuarioOuEmailBackend(ModelBackend):
    """Permite login com `username` ou com o e-mail cadastrado."""

    def authenticate(self, request, username=None, password=None, **kwargs):
        Usuario = get_user_model()
        if username is None:
            username = kwargs.get(Usuario.USERNAME_FIELD)
        if username is None or password is None:
            return None

        usuario = (
            Usuario.objects.filter(
                Q(username__iexact=username) | Q(email__iexact=username)
            )
            .order_by("pk")
            .first()
        )
        if usuario is None:
            # Roda o hasher mesmo assim para não vazar a existência do usuário.
            Usuario().set_password(password)
            return None

        if usuario.check_password(password) and self.user_can_authenticate(usuario):
            return usuario
        return None
