"""Testes do catálogo: páginas públicas, filtros e busca."""

from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from personalizacao.models import Cor, ParteCorDisponivel, ParteProduto

from .models import Categoria, Favorito, Produto

Usuario = get_user_model()


class BaseCatalogo(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.amigurumis = Categoria.objects.create(nome="Amigurumis", emoji="🐰")
        cls.bolsas = Categoria.objects.create(nome="Bolsas", emoji="👜")

        cls.coelho = Produto.objects.create(
            nome="Coelhinho Nina", categoria=cls.amigurumis, descricao="Bichinho fofo",
            descricao_curta="O mais fofo", preco_base=Decimal("119.90"),
            prazo_base_dias=12, destaque=True,
        )
        cls.bolsa = Produto.objects.create(
            nome="Bolsa Amora", categoria=cls.bolsas, descricao="Bolsa estruturada",
            preco_base=Decimal("189.90"), prazo_base_dias=20,
        )
        cls.chaveiro = Produto.objects.create(
            nome="Chaveiro Coração", categoria=cls.amigurumis, descricao="Mimo",
            preco_base=Decimal("24.90"), prazo_base_dias=3,
            pronta_entrega=True, personalizavel=False,
        )
        cls.inativo = Produto.objects.create(
            nome="Peça antiga", categoria=cls.bolsas, descricao="fora de linha",
            preco_base=Decimal("10.00"), ativo=False,
        )

        cls.cor = Cor.objects.create(nome="Lilás", hex="#C9A7EB")
        parte = ParteProduto.objects.create(
            produto=cls.coelho, nome_parte="Corpo", mesh_id_no_modelo="corpo"
        )
        ParteCorDisponivel.objects.create(parte=parte, cor=cls.cor, padrao=True)


class PaginasPublicasTests(BaseCatalogo):
    def test_home(self):
        resposta = self.client.get(reverse("catalogo:home"))
        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, "Coelhinho Nina")

    def test_catalogo_esconde_produtos_inativos(self):
        resposta = self.client.get(reverse("catalogo:lista"))
        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, "Coelhinho Nina")
        self.assertNotContains(resposta, "Peça antiga")

    def test_pagina_de_produto(self):
        resposta = self.client.get(self.coelho.get_absolute_url())
        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, "Coelhinho Nina")
        self.assertContains(resposta, "produto-data")  # payload do visualizador 3D

    def test_produto_inativo_da_404(self):
        resposta = self.client.get(self.inativo.get_absolute_url())
        self.assertEqual(resposta.status_code, 404)

    def test_paginas_institucionais(self):
        for nome in ("catalogo:sobre", "catalogo:contato"):
            with self.subTest(pagina=nome):
                self.assertEqual(self.client.get(reverse(nome)).status_code, 200)

        for tipo in ("trocas", "privacidade", "termos"):
            with self.subTest(politica=tipo):
                resposta = self.client.get(reverse("catalogo:legal", args=[tipo]))
                self.assertEqual(resposta.status_code, 200)

    def test_politica_inexistente_redireciona(self):
        resposta = self.client.get(reverse("catalogo:legal", args=["inventada"]))
        self.assertEqual(resposta.status_code, 302)


class FiltrosTests(BaseCatalogo):
    def test_filtro_por_categoria(self):
        resposta = self.client.get(self.bolsas.get_absolute_url())
        self.assertContains(resposta, "Bolsa Amora")
        self.assertNotContains(resposta, "Coelhinho Nina")

    def test_busca_por_termo(self):
        resposta = self.client.get(reverse("catalogo:lista"), {"q": "bolsa"})
        self.assertContains(resposta, "Bolsa Amora")
        self.assertNotContains(resposta, "Coelhinho Nina")

    def test_filtro_por_faixa_de_preco(self):
        resposta = self.client.get(reverse("catalogo:lista"), {"preco_max": "100"})
        self.assertContains(resposta, "Chaveiro Coração")
        self.assertNotContains(resposta, "Bolsa Amora")

    def test_filtro_pronta_entrega(self):
        resposta = self.client.get(
            reverse("catalogo:lista"), {"disponibilidade": "pronta_entrega"}
        )
        self.assertContains(resposta, "Chaveiro Coração")
        self.assertNotContains(resposta, "Bolsa Amora")

    def test_filtro_por_cor(self):
        resposta = self.client.get(reverse("catalogo:lista"), {"cor": self.cor.slug})
        self.assertContains(resposta, "Coelhinho Nina")
        self.assertNotContains(resposta, "Bolsa Amora")

    def test_filtro_por_prazo(self):
        resposta = self.client.get(reverse("catalogo:lista"), {"prazo_max": "5"})
        self.assertContains(resposta, "Chaveiro Coração")
        self.assertNotContains(resposta, "Bolsa Amora")

    def test_ordenacao_por_menor_preco(self):
        resposta = self.client.get(reverse("catalogo:lista"), {"ordem": "menor_preco"})
        produtos = list(resposta.context["produtos"])
        self.assertEqual(produtos[0], self.chaveiro)

    def test_filtro_com_valor_invalido_nao_quebra(self):
        resposta = self.client.get(
            reverse("catalogo:lista"), {"preco_min": "abc", "prazo_max": "xyz"}
        )
        self.assertEqual(resposta.status_code, 200)


class BuscaAutocompleteTests(BaseCatalogo):
    def test_autocomplete_devolve_resultados(self):
        resposta = self.client.get(reverse("catalogo:autocomplete"), {"q": "coelh"})
        dados = resposta.json()
        self.assertEqual(len(dados["resultados"]), 1)
        self.assertEqual(dados["resultados"][0]["nome"], "Coelhinho Nina")

    def test_autocomplete_ignora_termo_curto(self):
        resposta = self.client.get(reverse("catalogo:autocomplete"), {"q": "c"})
        self.assertEqual(resposta.json()["resultados"], [])


class FavoritosTests(BaseCatalogo):
    def setUp(self):
        self.usuario = Usuario.objects.create_user(
            username="maria", email="maria@exemplo.com", password="croche123"
        )
        self.client.force_login(self.usuario)

    def test_favoritar_e_desfavoritar(self):
        url = reverse("catalogo:favoritar", args=[self.coelho.slug])

        self.client.post(url, headers={"x-requested-with": "XMLHttpRequest"})
        self.assertTrue(Favorito.objects.filter(usuario=self.usuario, produto=self.coelho).exists())

        self.client.post(url, headers={"x-requested-with": "XMLHttpRequest"})
        self.assertFalse(Favorito.objects.filter(usuario=self.usuario, produto=self.coelho).exists())

    def test_favoritar_exige_login(self):
        self.client.logout()
        resposta = self.client.post(reverse("catalogo:favoritar", args=[self.coelho.slug]))
        self.assertEqual(resposta.status_code, 302)


class ModeloProdutoTests(BaseCatalogo):
    def test_slug_gerado_automaticamente(self):
        self.assertEqual(self.coelho.slug, "coelhinho-nina")

    def test_slug_duplicado_ganha_sufixo(self):
        outro = Produto.objects.create(
            nome="Coelhinho Nina", categoria=self.amigurumis, descricao="outro",
            preco_base=Decimal("50.00"),
        )
        self.assertEqual(outro.slug, "coelhinho-nina-2")

    def test_preco_vigente_considera_promocao(self):
        self.coelho.preco_promocional = Decimal("99.90")
        self.coelho.save()
        self.assertEqual(self.coelho.preco_vigente, Decimal("99.90"))
        self.assertTrue(self.coelho.em_promocao)
        self.assertEqual(self.coelho.desconto_percentual, 17)

    def test_promocao_maior_que_o_preco_e_ignorada(self):
        self.coelho.preco_promocional = Decimal("999.00")
        self.coelho.save()
        self.assertEqual(self.coelho.preco_vigente, self.coelho.preco_base)
        self.assertFalse(self.coelho.em_promocao)
