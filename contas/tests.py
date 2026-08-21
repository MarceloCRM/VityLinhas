"""Testes de conta, autenticação e endereços."""

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import Endereco

Usuario = get_user_model()


class CadastroLoginTests(TestCase):
    def test_cadastro_cria_conta_e_ja_loga(self):
        resposta = self.client.post(
            reverse("contas:cadastro"),
            {
                "first_name": "Maria",
                "last_name": "Souza",
                "username": "maria",
                "email": "Maria@Exemplo.com",
                "telefone": "(11) 98888-7777",
                "password1": "croche-forte-123",
                "password2": "croche-forte-123",
            },
        )
        self.assertEqual(resposta.status_code, 302)

        usuario = Usuario.objects.get(username="maria")
        self.assertEqual(usuario.email, "maria@exemplo.com")  # normalizado
        self.assertEqual(usuario.tipo, Usuario.Tipo.CLIENTE)
        self.assertEqual(self.client.session["_auth_user_id"], str(usuario.pk))

    def test_email_duplicado_e_recusado(self):
        Usuario.objects.create_user(
            username="joao", email="maria@exemplo.com", password="x123456789"
        )
        resposta = self.client.post(
            reverse("contas:cadastro"),
            {
                "first_name": "Maria", "username": "maria", "email": "maria@exemplo.com",
                "password1": "croche-forte-123", "password2": "croche-forte-123",
            },
        )
        self.assertEqual(resposta.status_code, 200)
        self.assertFalse(Usuario.objects.filter(username="maria").exists())

    def test_login_com_usuario_ou_email(self):
        Usuario.objects.create_user(
            username="maria", email="maria@exemplo.com", password="croche123"
        )
        for credencial in ("maria", "maria@exemplo.com", "MARIA@EXEMPLO.COM"):
            with self.subTest(credencial=credencial):
                self.client.logout()
                resposta = self.client.post(
                    reverse("contas:entrar"),
                    {"username": credencial, "password": "croche123"},
                )
                self.assertEqual(resposta.status_code, 302)
                self.assertIn("_auth_user_id", self.client.session)

    def test_senha_errada_nao_loga(self):
        Usuario.objects.create_user(
            username="maria", email="maria@exemplo.com", password="croche123"
        )
        resposta = self.client.post(
            reverse("contas:entrar"), {"username": "maria", "password": "errada"}
        )
        self.assertEqual(resposta.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_recuperacao_de_senha_envia_email(self):
        from django.core import mail

        Usuario.objects.create_user(
            username="maria", email="maria@exemplo.com", password="croche123"
        )
        self.client.post(reverse("contas:senha_recuperar"), {"email": "maria@exemplo.com"})
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("/conta/senha/nova/", mail.outbox[0].body)


class EnderecoTests(TestCase):
    def setUp(self):
        self.usuario = Usuario.objects.create_user(
            username="maria", email="maria@exemplo.com", password="croche123",
            first_name="Maria",
        )
        self.client.force_login(self.usuario)

    def dados_endereco(self, **extra):
        return {
            "apelido": "Casa",
            "destinatario": "Maria Souza",
            "cep": "01310100",
            "rua": "Avenida Paulista",
            "numero": "1000",
            "bairro": "Bela Vista",
            "cidade": "São Paulo",
            "estado": "SP",
        } | extra

    def test_primeiro_endereco_vira_principal(self):
        self.client.post(reverse("contas:endereco_novo"), self.dados_endereco())
        endereco = Endereco.objects.get(usuario=self.usuario)
        self.assertTrue(endereco.principal)
        self.assertEqual(endereco.cep, "01310-100")  # formatado

    def test_so_existe_um_endereco_principal(self):
        self.client.post(reverse("contas:endereco_novo"), self.dados_endereco())
        self.client.post(
            reverse("contas:endereco_novo"),
            self.dados_endereco(apelido="Trabalho", numero="200", principal="on"),
        )
        principais = Endereco.objects.filter(usuario=self.usuario, principal=True)
        self.assertEqual(principais.count(), 1)
        self.assertEqual(principais.first().apelido, "Trabalho")

    def test_cep_invalido_e_recusado(self):
        resposta = self.client.post(
            reverse("contas:endereco_novo"), self.dados_endereco(cep="123")
        )
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(Endereco.objects.count(), 0)

    def test_nao_edita_endereco_de_outro_usuario(self):
        outro = Usuario.objects.create_user(
            username="joao", email="joao@exemplo.com", password="croche123"
        )
        endereco = Endereco.objects.create(
            usuario=outro, destinatario="João", cep="20000-000", rua="Rua X",
            numero="1", bairro="Centro", cidade="Rio", estado="RJ",
        )
        resposta = self.client.get(reverse("contas:endereco_editar", args=[endereco.pk]))
        self.assertEqual(resposta.status_code, 404)


class PainelTests(TestCase):
    def setUp(self):
        self.usuario = Usuario.objects.create_user(
            username="maria", email="maria@exemplo.com", password="croche123",
            first_name="Maria",
        )

    def test_paginas_da_conta_exigem_login(self):
        for nome in ("contas:painel", "contas:perfil", "contas:enderecos", "contas:favoritos"):
            with self.subTest(pagina=nome):
                resposta = self.client.get(reverse(nome))
                self.assertEqual(resposta.status_code, 302)
                self.assertIn("/conta/entrar/", resposta["Location"])

    def test_painel_logado(self):
        self.client.force_login(self.usuario)
        resposta = self.client.get(reverse("contas:painel"))
        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, "Maria")

    def test_editar_perfil(self):
        self.client.force_login(self.usuario)
        self.client.post(
            reverse("contas:perfil"),
            {
                "first_name": "Mariazinha", "last_name": "Souza",
                "email": "maria@exemplo.com", "telefone": "(11) 90000-0000",
            },
        )
        self.usuario.refresh_from_db()
        self.assertEqual(self.usuario.first_name, "Mariazinha")
