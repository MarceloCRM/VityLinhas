"""Testes do carrinho, cupons e fechamento de pedido."""

from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from catalogo.models import Categoria, Produto
from contas.models import Endereco
from personalizacao.models import Cor, ParteCorDisponivel, ParteProduto, VariacaoTamanho

from .models import Carrinho, Cupom, Pedido
from .services import (
    adicionar_item,
    calcular_totais,
    fechar_pedido,
    revalidar_carrinho,
)

Usuario = get_user_model()


class BasePedidos(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.categoria = Categoria.objects.create(nome="Amigurumis")
        cls.produto = Produto.objects.create(
            nome="Coelhinho",
            categoria=cls.categoria,
            descricao="fofo",
            preco_base=Decimal("100.00"),
            prazo_base_dias=10,
        )
        cls.cor = Cor.objects.create(nome="Lilás", hex="#C9A7EB")
        cls.corpo = ParteProduto.objects.create(
            produto=cls.produto, nome_parte="Corpo", mesh_id_no_modelo="corpo"
        )
        ParteCorDisponivel.objects.create(parte=cls.corpo, cor=cls.cor, padrao=True)
        cls.tamanho = VariacaoTamanho.objects.create(
            produto=cls.produto, tamanho="M", padrao=True
        )

        cls.cliente = Usuario.objects.create_user(
            username="maria", email="maria@exemplo.com", password="croche123",
            first_name="Maria",
        )
        cls.endereco = Endereco.objects.create(
            usuario=cls.cliente, destinatario="Maria", cep="01310-100",
            rua="Av. Paulista", numero="1000", bairro="Bela Vista",
            cidade="São Paulo", estado="SP", principal=True,
        )

    def configuracao(self):
        return {
            "tamanho_id": self.tamanho.pk,
            "partes": [{"parte_id": self.corpo.pk, "cor_id": self.cor.pk}],
        }


class CarrinhoTests(BasePedidos):
    def test_adicionar_item_calcula_preco_no_servidor(self):
        carrinho = Carrinho.objects.create(usuario=self.cliente)
        item, resultado = adicionar_item(carrinho, self.produto, self.configuracao(), 2)

        self.assertTrue(resultado.valido)
        self.assertEqual(item.preco_calculado, Decimal("100.00"))
        self.assertEqual(item.quantidade, 2)
        self.assertEqual(carrinho.subtotal, Decimal("200.00"))

    def test_mesma_personalizacao_soma_quantidade(self):
        carrinho = Carrinho.objects.create(usuario=self.cliente)
        adicionar_item(carrinho, self.produto, self.configuracao(), 1)
        adicionar_item(carrinho, self.produto, self.configuracao(), 2)

        self.assertEqual(carrinho.itens.count(), 1)
        self.assertEqual(carrinho.itens.first().quantidade, 3)

    def test_configuracao_invalida_nao_entra_no_carrinho(self):
        carrinho = Carrinho.objects.create(usuario=self.cliente)
        item, resultado = adicionar_item(carrinho, self.produto, {"partes": []}, 1)

        self.assertIsNone(item)
        self.assertFalse(resultado.valido)
        self.assertEqual(carrinho.itens.count(), 0)

    def test_preco_enviado_pelo_cliente_e_ignorado(self):
        """Regra de ouro: nunca confiar no preço vindo do navegador."""
        carrinho = Carrinho.objects.create(usuario=self.cliente)
        configuracao = self.configuracao() | {"preco_calculado": 1.0, "prazo_estimado_dias": 0}
        item, _ = adicionar_item(carrinho, self.produto, configuracao, 1)

        self.assertEqual(item.preco_calculado, Decimal("100.00"))
        self.assertEqual(item.prazo_dias, 10)

    def test_revalidacao_atualiza_preco_alterado_pela_artesa(self):
        carrinho = Carrinho.objects.create(usuario=self.cliente)
        adicionar_item(carrinho, self.produto, self.configuracao(), 1)

        self.produto.preco_base = Decimal("150.00")
        self.produto.save(update_fields=["preco_base"])

        avisos = revalidar_carrinho(carrinho)
        self.assertTrue(any("atualizado" in aviso for aviso in avisos))
        self.assertEqual(carrinho.itens.first().preco_calculado, Decimal("150.00"))

    def test_revalidacao_remove_produto_desativado(self):
        carrinho = Carrinho.objects.create(usuario=self.cliente)
        adicionar_item(carrinho, self.produto, self.configuracao(), 1)

        self.produto.ativo = False
        self.produto.save(update_fields=["ativo"])

        avisos = revalidar_carrinho(carrinho)
        self.assertTrue(avisos)
        self.assertEqual(carrinho.itens.count(), 0)

    def test_frete_gratis_acima_do_limite(self):
        carrinho = Carrinho.objects.create(usuario=self.cliente)
        adicionar_item(carrinho, self.produto, self.configuracao(), 1)
        self.assertGreater(carrinho.frete_estimado(), Decimal("0.00"))

        carrinho.itens.update(quantidade=5)  # 500,00
        self.assertEqual(carrinho.frete_estimado(), Decimal("0.00"))

    def test_prazo_do_carrinho_e_o_da_peca_mais_demorada(self):
        outro = Produto.objects.create(
            nome="Manta", categoria=self.categoria, descricao="x",
            preco_base=Decimal("50.00"), prazo_base_dias=25, personalizavel=False,
        )
        carrinho = Carrinho.objects.create(usuario=self.cliente)
        adicionar_item(carrinho, self.produto, self.configuracao(), 1)
        adicionar_item(carrinho, outro, {}, 1)

        self.assertEqual(carrinho.prazo_producao, 25)


class CupomTests(BasePedidos):
    def setUp(self):
        self.carrinho = Carrinho.objects.create(usuario=self.cliente)
        adicionar_item(self.carrinho, self.produto, self.configuracao(), 1)

    def test_cupom_percentual(self):
        cupom = Cupom.objects.create(codigo="off10", tipo_desconto="percentual", valor=10)
        totais = calcular_totais(self.carrinho, cupom)
        self.assertEqual(totais["desconto"], Decimal("10.00"))
        self.assertEqual(cupom.codigo, "OFF10")  # normalizado no save

    def test_cupom_de_frete_gratis_zera_o_frete(self):
        cupom = Cupom.objects.create(codigo="FRETE", tipo_desconto="frete_gratis")
        totais = calcular_totais(self.carrinho, cupom)
        self.assertEqual(totais["frete"], Decimal("0.00"))
        self.assertEqual(totais["desconto"], Decimal("0.00"))

    def test_cupom_expirado_e_recusado(self):
        cupom = Cupom.objects.create(
            codigo="VELHO", tipo_desconto="fixo", valor=Decimal("50.00"),
            validade_fim=timezone.now() - timezone.timedelta(days=1),
        )
        self.assertFalse(cupom.valido_para(self.carrinho.subtotal))
        self.assertEqual(calcular_totais(self.carrinho, cupom)["desconto"], Decimal("0.00"))

    def test_cupom_com_valor_minimo(self):
        cupom = Cupom.objects.create(
            codigo="MIN", tipo_desconto="fixo", valor=Decimal("25.00"),
            valor_minimo=Decimal("200.00"),
        )
        self.assertIn("a partir de", cupom.motivo_invalidez(self.carrinho.subtotal))

    def test_desconto_nunca_passa_do_subtotal(self):
        cupom = Cupom.objects.create(codigo="MEGA", tipo_desconto="fixo", valor=Decimal("999.00"))
        totais = calcular_totais(self.carrinho, cupom)
        self.assertEqual(totais["desconto"], Decimal("100.00"))
        self.assertEqual(totais["total"], totais["frete"])


class FechamentoPedidoTests(BasePedidos):
    def test_pedido_guarda_snapshot_imutavel(self):
        carrinho = Carrinho.objects.create(usuario=self.cliente)
        adicionar_item(carrinho, self.produto, self.configuracao(), 2)

        pedido = fechar_pedido(
            carrinho=carrinho, usuario=self.cliente, endereco=self.endereco,
            forma_pagamento=Pedido.FormaPagamento.PIX,
        )

        item = pedido.itens.first()
        self.assertEqual(item.produto_nome, "Coelhinho")
        self.assertEqual(item.preco_unitario, Decimal("100.00"))
        self.assertEqual(item.configuracao_json["partes"][0]["cor"], "Lilás")

        # Alterar o cadastro depois não pode mexer no pedido já feito.
        self.produto.nome = "Coelhinho v2"
        self.produto.preco_base = Decimal("999.00")
        self.produto.save()
        self.cor.nome = "Roxo"
        self.cor.save()

        item.refresh_from_db()
        self.assertEqual(item.produto_nome, "Coelhinho")
        self.assertEqual(item.preco_unitario, Decimal("100.00"))
        self.assertEqual(item.configuracao_json["partes"][0]["cor"], "Lilás")

    def test_pedido_esvazia_e_finaliza_o_carrinho(self):
        carrinho = Carrinho.objects.create(usuario=self.cliente)
        adicionar_item(carrinho, self.produto, self.configuracao(), 1)
        fechar_pedido(
            carrinho=carrinho, usuario=self.cliente, endereco=self.endereco,
            forma_pagamento=Pedido.FormaPagamento.PIX,
        )
        carrinho.refresh_from_db()
        self.assertTrue(carrinho.finalizado)
        self.assertEqual(carrinho.itens.count(), 0)

    def test_endereco_e_gravado_como_texto(self):
        carrinho = Carrinho.objects.create(usuario=self.cliente)
        adicionar_item(carrinho, self.produto, self.configuracao(), 1)
        pedido = fechar_pedido(
            carrinho=carrinho, usuario=self.cliente, endereco=self.endereco,
            forma_pagamento=Pedido.FormaPagamento.PIX,
        )
        self.assertIn("Av. Paulista", pedido.endereco_texto)

        self.endereco.rua = "Outra rua"
        self.endereco.save()
        pedido.refresh_from_db()
        self.assertIn("Av. Paulista", pedido.endereco_texto)

    def test_numero_do_pedido_e_sequencial(self):
        numeros = []
        for _ in range(3):
            carrinho = Carrinho.objects.create(usuario=self.cliente)
            adicionar_item(carrinho, self.produto, self.configuracao(), 1)
            pedido = fechar_pedido(
                carrinho=carrinho, usuario=self.cliente, endereco=self.endereco,
                forma_pagamento=Pedido.FormaPagamento.PIX,
            )
            numeros.append(pedido.numero)

        self.assertEqual(len(set(numeros)), 3)
        self.assertEqual(sorted(numeros), numeros)

    def test_historico_e_etapas_do_acompanhamento(self):
        carrinho = Carrinho.objects.create(usuario=self.cliente)
        adicionar_item(carrinho, self.produto, self.configuracao(), 1)
        pedido = fechar_pedido(
            carrinho=carrinho, usuario=self.cliente, endereco=self.endereco,
            forma_pagamento=Pedido.FormaPagamento.PIX,
        )
        self.assertEqual(pedido.historico.count(), 1)

        pedido.registrar_status(Pedido.Status.EM_PRODUCAO, "Começamos!")
        self.assertEqual(pedido.historico.count(), 2)

        etapas = pedido.etapas
        self.assertTrue(etapas[0]["concluida"])
        self.assertTrue(etapas[1]["atual"])
        self.assertFalse(etapas[4]["concluida"])

    def test_carrinho_vazio_nao_vira_pedido(self):
        carrinho = Carrinho.objects.create(usuario=self.cliente)
        with self.assertRaises(ValueError):
            fechar_pedido(
                carrinho=carrinho, usuario=self.cliente, endereco=self.endereco,
                forma_pagamento=Pedido.FormaPagamento.PIX,
            )


class FluxoWebTests(BasePedidos):
    def test_adicionar_ao_carrinho_por_json(self):
        resposta = self.client.post(
            reverse("pedidos:adicionar", args=[self.produto.slug]),
            data={"configuracao": self.configuracao(), "quantidade": 1},
            content_type="application/json",
        )
        self.assertEqual(resposta.status_code, 200)
        dados = resposta.json()
        self.assertTrue(dados["ok"])
        self.assertEqual(dados["quantidade_carrinho"], 1)

    def test_adicionar_com_configuracao_invalida_devolve_400(self):
        resposta = self.client.post(
            reverse("pedidos:adicionar", args=[self.produto.slug]),
            data={"configuracao": {"partes": []}},
            content_type="application/json",
        )
        self.assertEqual(resposta.status_code, 400)
        self.assertFalse(resposta.json()["ok"])

    def test_carrinho_anonimo_e_mesclado_ao_logar(self):
        self.client.post(
            reverse("pedidos:adicionar", args=[self.produto.slug]),
            data={"configuracao": self.configuracao(), "quantidade": 2},
            content_type="application/json",
        )
        self.assertEqual(Carrinho.objects.filter(usuario__isnull=True).count(), 1)

        self.client.post(
            reverse("contas:entrar"), {"username": "maria", "password": "croche123"}
        )
        carrinho = Carrinho.objects.get(usuario=self.cliente, finalizado=False)
        self.assertEqual(carrinho.quantidade_total, 2)

    def test_checkout_completo(self):
        self.client.force_login(self.cliente)
        self.client.post(
            reverse("pedidos:adicionar", args=[self.produto.slug]),
            data={"configuracao": self.configuracao(), "quantidade": 1},
            content_type="application/json",
        )

        resposta = self.client.post(
            reverse("pedidos:checkout"),
            {
                "endereco": self.endereco.pk,
                "forma_pagamento": Pedido.FormaPagamento.PIX,
                "parcelas": 1,
                "aceita_termos": "on",
            },
        )
        self.assertEqual(resposta.status_code, 302)
        pedido = Pedido.objects.get(usuario=self.cliente)
        self.assertEqual(pedido.status, Pedido.Status.RECEBIDO)
        self.assertEqual(pedido.itens.count(), 1)

    def test_checkout_exige_login(self):
        resposta = self.client.get(reverse("pedidos:checkout"))
        self.assertEqual(resposta.status_code, 302)
        self.assertIn("/conta/entrar/", resposta["Location"])

    def test_cliente_nao_ve_pedido_de_outro(self):
        outro = Usuario.objects.create_user(
            username="joao", email="joao@exemplo.com", password="croche123"
        )
        carrinho = Carrinho.objects.create(usuario=self.cliente)
        adicionar_item(carrinho, self.produto, self.configuracao(), 1)
        pedido = fechar_pedido(
            carrinho=carrinho, usuario=self.cliente, endereco=self.endereco,
            forma_pagamento=Pedido.FormaPagamento.PIX,
        )

        self.client.force_login(outro)
        resposta = self.client.get(reverse("pedidos:detalhe", args=[pedido.numero]))
        self.assertEqual(resposta.status_code, 404)

    def test_calculo_de_frete_por_cep(self):
        resposta = self.client.get(reverse("pedidos:calcular_frete"), {"cep": "01310100"})
        self.assertEqual(resposta.status_code, 200)
        self.assertTrue(resposta.json()["ok"])

        invalida = self.client.get(reverse("pedidos:calcular_frete"), {"cep": "123"})
        self.assertEqual(invalida.status_code, 400)
