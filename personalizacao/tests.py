"""Testes das regras de personalização (preço, prazo e validação)."""

from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from catalogo.models import Categoria, Produto

from .glb import (
    MODELOS_DEMONSTRACAO,
    _corrigir_orientacao,
    caixa,
    cilindro,
    coelho_amigurumi,
    cone,
    esfera,
    toro,
)
from .models import Cor, ParteCorDisponivel, ParteProduto, PersonalizacaoSalva, VariacaoTamanho
from .services import (
    calcular_personalizacao,
    configuracao_padrao,
    dados_produto_para_json,
    formatar_moeda,
    resumo_legivel,
)


class BaseCroche(TestCase):
    """Monta um produto personalizável completo para os testes."""

    @classmethod
    def setUpTestData(cls):
        cls.categoria = Categoria.objects.create(nome="Amigurumis")
        cls.produto = Produto.objects.create(
            nome="Coelhinho",
            categoria=cls.categoria,
            descricao="Bichinho fofo",
            preco_base=Decimal("100.00"),
            prazo_base_dias=10,
            permite_observacao=True,
            acrescimo_observacao=Decimal("20.00"),
            dias_observacao=2,
        )

        cls.lilas = Cor.objects.create(nome="Lilás", hex="#C9A7EB")
        cls.rosa = Cor.objects.create(nome="Rosa", hex="#F7C9DE")
        cls.pelucia = Cor.objects.create(
            nome="Pelúcia", hex="#FFFFFF", textura=Cor.Textura.PELUDO,
            custo_adicional=Decimal("15.00"), dias_adicionais=3,
        )

        cls.corpo = ParteProduto.objects.create(
            produto=cls.produto, nome_parte="Corpo", mesh_id_no_modelo="corpo",
            obrigatoria=True, ordem=0,
        )
        cls.laco = ParteProduto.objects.create(
            produto=cls.produto, nome_parte="Laço", mesh_id_no_modelo="laco",
            obrigatoria=False, permite_remover=True, ordem=1,
        )

        ParteCorDisponivel.objects.create(parte=cls.corpo, cor=cls.lilas, padrao=True)
        ParteCorDisponivel.objects.create(parte=cls.corpo, cor=cls.pelucia)
        ParteCorDisponivel.objects.create(
            parte=cls.laco, cor=cls.rosa, padrao=True, acrescimo_extra=Decimal("5.00")
        )

        cls.tamanho_m = VariacaoTamanho.objects.create(
            produto=cls.produto, tamanho="M", padrao=True, ordem=0
        )
        cls.tamanho_g = VariacaoTamanho.objects.create(
            produto=cls.produto, tamanho="G", acrescimo_preco=Decimal("40.00"),
            acrescimo_dias=4, fator_escala=Decimal("1.30"), ordem=1,
        )


class CalculoPersonalizacaoTests(BaseCroche):
    def test_configuracao_basica_soma_acrescimos(self):
        resultado = calcular_personalizacao(
            self.produto,
            {
                "tamanho_id": self.tamanho_m.pk,
                "partes": [
                    {"parte_id": self.corpo.pk, "cor_id": self.lilas.pk},
                    {"parte_id": self.laco.pk, "cor_id": self.rosa.pk},
                ],
            },
        )
        self.assertTrue(resultado.valido)
        # 100 base + 5 do acréscimo específico do laço
        self.assertEqual(resultado.preco_unitario, Decimal("105.00"))
        self.assertEqual(resultado.prazo_dias, 10)

    def test_cor_especial_soma_custo_e_prazo(self):
        resultado = calcular_personalizacao(
            self.produto,
            {
                "tamanho_id": self.tamanho_m.pk,
                "partes": [
                    {"parte_id": self.corpo.pk, "cor_id": self.pelucia.pk},
                    {"parte_id": self.laco.pk, "cor_id": self.rosa.pk},
                ],
            },
        )
        self.assertEqual(resultado.preco_unitario, Decimal("120.00"))  # +15 pelúcia +5 laço
        self.assertEqual(resultado.prazo_dias, 13)  # +3 dias da pelúcia

    def test_tamanho_maior_soma_preco_e_dias(self):
        resultado = calcular_personalizacao(
            self.produto,
            {
                "tamanho_id": self.tamanho_g.pk,
                "partes": [{"parte_id": self.corpo.pk, "cor_id": self.lilas.pk}],
            },
        )
        # 100 base + 40 do tamanho G + 5 do laço (parte opcional na cor padrão)
        self.assertEqual(resultado.preco_unitario, Decimal("145.00"))
        self.assertEqual(resultado.prazo_dias, 14)
        self.assertEqual(resultado.configuracao["escala"], 1.3)

    def test_parte_opcional_omitida_assume_a_cor_padrao(self):
        """Não escolher ≠ remover: a peça sai com a cor padrão da parte."""
        resultado = calcular_personalizacao(
            self.produto,
            {
                "tamanho_id": self.tamanho_m.pk,
                "partes": [{"parte_id": self.corpo.pk, "cor_id": self.lilas.pk}],
            },
        )
        self.assertTrue(resultado.valido)
        laco = next(p for p in resultado.configuracao["partes"] if p["parte"] == "Laço")
        self.assertTrue(laco["incluido"])
        self.assertEqual(laco["cor"], "Rosa")
        self.assertEqual(resultado.preco_unitario, Decimal("105.00"))

    def test_parte_obrigatoria_sem_cor_e_invalida(self):
        resultado = calcular_personalizacao(
            self.produto, {"tamanho_id": self.tamanho_m.pk, "partes": []}
        )
        self.assertFalse(resultado.valido)
        self.assertIn("Corpo", " ".join(resultado.erros))

    def test_cor_nao_liberada_para_a_parte_e_recusada(self):
        resultado = calcular_personalizacao(
            self.produto,
            {
                "tamanho_id": self.tamanho_m.pk,
                # rosa não está liberada para o corpo
                "partes": [{"parte_id": self.corpo.pk, "cor_id": self.rosa.pk}],
            },
        )
        self.assertFalse(resultado.valido)

    def test_parte_removivel_pode_ser_retirada(self):
        resultado = calcular_personalizacao(
            self.produto,
            {
                "tamanho_id": self.tamanho_m.pk,
                "partes": [
                    {"parte_id": self.corpo.pk, "cor_id": self.lilas.pk},
                    {"parte_id": self.laco.pk, "incluido": False},
                ],
            },
        )
        self.assertTrue(resultado.valido)
        self.assertEqual(resultado.preco_unitario, Decimal("100.00"))
        laco = next(p for p in resultado.configuracao["partes"] if p["parte"] == "Laço")
        self.assertFalse(laco["incluido"])

    def test_parte_obrigatoria_nao_pode_ser_removida(self):
        resultado = calcular_personalizacao(
            self.produto,
            {
                "tamanho_id": self.tamanho_m.pk,
                "partes": [{"parte_id": self.corpo.pk, "incluido": False}],
            },
        )
        self.assertFalse(resultado.valido)

    def test_observacao_soma_preco_e_prazo(self):
        resultado = calcular_personalizacao(
            self.produto,
            {
                "tamanho_id": self.tamanho_m.pk,
                "observacao": "Bordar nome 'Alice'",
                "partes": [{"parte_id": self.corpo.pk, "cor_id": self.lilas.pk}],
            },
        )
        # 100 base + 20 do bordado + 5 do laço padrão
        self.assertEqual(resultado.preco_unitario, Decimal("125.00"))
        self.assertEqual(resultado.prazo_dias, 12)
        self.assertEqual(resultado.configuracao["observacao"], "Bordar nome 'Alice'")

    def test_observacao_longa_demais_e_recusada(self):
        resultado = calcular_personalizacao(
            self.produto,
            {
                "tamanho_id": self.tamanho_m.pk,
                "observacao": "x" * 300,
                "partes": [{"parte_id": self.corpo.pk, "cor_id": self.lilas.pk}],
            },
        )
        self.assertFalse(resultado.valido)

    def test_snapshot_guarda_nome_e_hex_da_cor(self):
        resultado = calcular_personalizacao(
            self.produto,
            {
                "tamanho_id": self.tamanho_m.pk,
                "partes": [{"parte_id": self.corpo.pk, "cor_id": self.lilas.pk}],
            },
        )
        corpo = resultado.configuracao["partes"][0]
        self.assertEqual(corpo["cor"], "Lilás")
        self.assertEqual(corpo["hex"], "#C9A7EB")
        self.assertEqual(corpo["mesh"], "corpo")

    def test_configuracao_padrao_usa_cores_marcadas_como_padrao(self):
        padrao = configuracao_padrao(self.produto)
        self.assertEqual(padrao["tamanho_id"], self.tamanho_m.pk)
        cores = {p["parte_id"]: p["cor_id"] for p in padrao["partes"]}
        self.assertEqual(cores[self.corpo.pk], self.lilas.pk)

    def test_dados_para_json_contem_partes_e_cores(self):
        dados = dados_produto_para_json(self.produto)
        self.assertEqual(len(dados["partes"]), 2)
        self.assertEqual(dados["partes"][0]["mesh"], "corpo")
        self.assertEqual(len(dados["partes"][0]["cores"]), 2)
        self.assertEqual(len(dados["tamanhos"]), 2)

    def test_entrada_invalida_nao_quebra(self):
        """Lixo vindo do navegador vira erro de validação, nunca exceção."""
        for entrada in (None, "texto", [1, 2, 3], {"partes": ["lixo", 42]}):
            with self.subTest(entrada=entrada):
                resultado = calcular_personalizacao(self.produto, entrada)
                self.assertFalse(resultado.valido)
                self.assertTrue(resultado.erros)


class FormatacaoTests(TestCase):
    def test_moeda_no_formato_brasileiro(self):
        self.assertEqual(formatar_moeda(Decimal("1234.5")), "R$ 1.234,50")
        self.assertEqual(formatar_moeda(0), "R$ 0,00")
        self.assertEqual(formatar_moeda(Decimal("1234567.89")), "R$ 1.234.567,89")

    def test_resumo_legivel(self):
        texto = resumo_legivel(
            {
                "tamanho": "M",
                "partes": [
                    {"parte": "Corpo", "cor": "Lilás", "incluido": True},
                    {"parte": "Laço", "incluido": False},
                ],
                "observacao": "Alice",
            }
        )
        self.assertIn("Tamanho M", texto)
        self.assertIn("Corpo: Lilás", texto)
        self.assertIn("sem laço", texto)


class ViewsPersonalizacaoTests(BaseCroche):
    def test_endpoint_recalcular_devolve_preco_do_servidor(self):
        resposta = self.client.post(
            reverse("personalizacao:recalcular", args=[self.produto.slug]),
            data={
                "configuracao": {
                    "tamanho_id": self.tamanho_g.pk,
                    "partes": [{"parte_id": self.corpo.pk, "cor_id": self.lilas.pk}],
                }
            },
            content_type="application/json",
        )
        self.assertEqual(resposta.status_code, 200)
        dados = resposta.json()
        self.assertTrue(dados["valido"])
        self.assertEqual(dados["preco"], "145.00")

    def test_endpoint_recalcular_devolve_400_em_configuracao_invalida(self):
        resposta = self.client.post(
            reverse("personalizacao:recalcular", args=[self.produto.slug]),
            data={"configuracao": {"partes": []}},
            content_type="application/json",
        )
        self.assertEqual(resposta.status_code, 400)
        self.assertFalse(resposta.json()["valido"])

    def test_salvar_personalizacao_gera_link_de_compartilhamento(self):
        resposta = self.client.post(
            reverse("personalizacao:salvar", args=[self.produto.slug]),
            data={
                "nome": "Coelhinho da Alice",
                "configuracao": {
                    "tamanho_id": self.tamanho_m.pk,
                    "partes": [{"parte_id": self.corpo.pk, "cor_id": self.lilas.pk}],
                },
            },
            content_type="application/json",
        )
        self.assertEqual(resposta.status_code, 200)
        codigo = resposta.json()["codigo"]

        salva = PersonalizacaoSalva.objects.get(codigo=codigo)
        self.assertEqual(salva.nome, "Coelhinho da Alice")
        self.assertEqual(salva.preco_calculado, Decimal("105.00"))

        pagina = self.client.get(salva.get_absolute_url())
        self.assertEqual(pagina.status_code, 200)
        self.assertContains(pagina, "Coelhinho da Alice")


class GeradorGlbTests(TestCase):
    def test_glb_gerado_tem_cabecalho_valido(self):
        dados = coelho_amigurumi()
        self.assertEqual(dados[:4], b"glTF")
        self.assertGreater(len(dados), 1000)
        # o tamanho declarado no cabeçalho bate com o arquivo
        tamanho = int.from_bytes(dados[8:12], "little")
        self.assertEqual(tamanho, len(dados))

    def test_glb_contem_os_meshes_nomeados(self):
        dados = coelho_amigurumi()
        for nome in ("corpo", "cabeca", "orelhas", "focinho", "patas", "laco"):
            self.assertIn(nome.encode(), dados)

    def test_todas_as_pecas_de_demonstracao_geram_glb(self):
        """Nenhuma peça do catálogo pode ficar sem modelo 3D."""
        for nome, gerador in MODELOS_DEMONSTRACAO.items():
            with self.subTest(peca=nome):
                dados = gerador()
                self.assertEqual(dados[:4], b"glTF")
                self.assertIn(b"TEXCOORD_0", dados)
                self.assertIn(b'"alphaMode":"OPAQUE"', dados)

    def test_glb_declara_material_opaco(self):
        """Peça de crochê é sólida — nada de material transparente."""
        dados = coelho_amigurumi()
        self.assertIn(b'"alphaMode":"OPAQUE"', dados)
        self.assertNotIn(b"BLEND", dados)
        self.assertNotIn(b"KHR_materials_transmission", dados)


class OrientacaoDosTriangulosTests(TestCase):
    """
    Todo triângulo precisa apontar para fora da peça.

    Com o winding invertido o backface culling descarta a face voltada para a
    câmera e a peça aparece "transparente" — dá para ver o interior dela.
    """

    PRIMITIVAS = {
        "esfera": lambda: esfera((0, 0, 0), (1, 1.2, 0.8), segmentos=12, aneis=8),
        "caixa": lambda: caixa((0, 0, 0), (1, 2, 3)),
        "toro": lambda: toro((0, 0, 0), 1.0, 0.25, segmentos=12, aneis=10),
        "toro_deitado": lambda: toro((0, 0, 0), 1.0, 0.2, segmentos=12, aneis=10, plano="xz"),
        "cilindro": lambda: cilindro((0, 0, 0), 0.8, 1.5, segmentos=12),
        "cilindro_sem_tampa": lambda: cilindro((0, 0, 0), 0.8, 1.5, segmentos=12, tampas=False),
        "cone": lambda: cone((0, 0, 0), 0.7, 1.1, segmentos=12),
        "cone_invertido": lambda: cone((0, 0, 0), 0.7, 1.1, segmentos=12, invertido=True),
    }

    @staticmethod
    def _triangulos_invertidos(posicoes, normais, indices) -> int:
        invertidos = 0
        for t in range(0, len(indices), 3):
            i0, i1, i2 = indices[t], indices[t + 1], indices[t + 2]
            p0, p1, p2 = posicoes[i0], posicoes[i1], posicoes[i2]
            a1 = [p1[k] - p0[k] for k in range(3)]
            a2 = [p2[k] - p0[k] for k in range(3)]
            geometrica = (
                a1[1] * a2[2] - a1[2] * a2[1],
                a1[2] * a2[0] - a1[0] * a2[2],
                a1[0] * a2[1] - a1[1] * a2[0],
            )
            media = [
                (normais[i0][k] + normais[i1][k] + normais[i2][k]) / 3 for k in range(3)
            ]
            if sum(geometrica[k] * media[k] for k in range(3)) < 0:
                invertidos += 1
        return invertidos

    def test_correcao_deixa_todas_as_faces_para_fora(self):
        for nome, gerar in self.PRIMITIVAS.items():
            with self.subTest(primitiva=nome):
                posicoes, normais, uvs, indices = gerar()
                corrigidos = _corrigir_orientacao(posicoes, normais, indices)
                self.assertEqual(
                    self._triangulos_invertidos(posicoes, normais, corrigidos),
                    0,
                    f"{nome} ainda tem faces viradas para dentro",
                )

    def test_correcao_preserva_a_quantidade_de_triangulos(self):
        posicoes, normais, uvs, indices = esfera(segmentos=8, aneis=6)
        corrigidos = _corrigir_orientacao(posicoes, normais, indices)
        self.assertEqual(len(corrigidos), len(indices))
        self.assertEqual(sorted(corrigidos), sorted(indices))

    def test_todas_as_primitivas_tem_uv_por_vertice(self):
        """Sem UV não há como aplicar a trama de crochê no visualizador."""
        for nome, gerar in self.PRIMITIVAS.items():
            with self.subTest(primitiva=nome):
                posicoes, normais, uvs, indices = gerar()
                self.assertEqual(len(uvs), len(posicoes))
                self.assertEqual(len(normais), len(posicoes))
                self.assertTrue(all(len(uv) == 2 for uv in uvs))

    def test_uv_fecha_a_volta_em_numero_inteiro_de_ladrilhos(self):
        """É o que evita emenda visível na trama ao dar a volta na peça."""
        posicoes, normais, uvs, indices = esfera((0, 0, 0), (1, 1, 1), segmentos=16, aneis=8)
        primeiro_u = uvs[0][0]
        ultimo_u = uvs[16][0]  # mesma volta, ponto onde ela fecha
        self.assertEqual(primeiro_u, 0.0)
        self.assertEqual(ultimo_u, round(ultimo_u))
