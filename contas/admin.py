"""Admin de usuários e endereços."""

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import Endereco, Usuario


class EnderecoInline(admin.TabularInline):
    model = Endereco
    extra = 0
    fields = ("apelido", "destinatario", "rua", "numero", "bairro", "cidade", "estado", "cep", "principal")


@admin.register(Usuario)
class UsuarioAdmin(UserAdmin):
    list_display = ("username", "email", "first_name", "last_name", "tipo", "is_staff", "criado_em")
    list_filter = ("tipo", "is_staff", "is_superuser", "is_active", "aceita_novidades")
    search_fields = ("username", "email", "first_name", "last_name", "telefone")
    ordering = ("-criado_em",)
    inlines = [EnderecoInline]

    fieldsets = UserAdmin.fieldsets + (
        ("Ateliê", {"fields": ("telefone", "tipo", "aceita_novidades")}),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ("Ateliê", {"fields": ("email", "first_name", "last_name", "telefone", "tipo")}),
    )


@admin.register(Endereco)
class EnderecoAdmin(admin.ModelAdmin):
    list_display = ("usuario", "apelido", "cidade", "estado", "cep", "principal")
    list_filter = ("estado", "principal")
    search_fields = ("usuario__username", "usuario__email", "cidade", "cep", "rua")
    autocomplete_fields = ("usuario",)
