"""
Popula o banco com um ateliê de demonstração completo.

    python manage.py criar_dados_exemplo

Cria categorias, cores de fio, peças com modelo 3D gerado na hora, partes
personalizáveis, tamanhos, cupons, depoimentos e usuários de teste.
Use `--limpar` para recomeçar do zero.
"""

from __future__ import annotations

import io
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from catalogo.models import Avaliacao, Categoria, Depoimento, ImagemProduto, Produto
from contas.models import Endereco
from pedidos.models import Cupom
from personalizacao.glb import MODELOS_DEMONSTRACAO
from personalizacao.models import (
    Cor,
    ParteCorDisponivel,
    ParteProduto,
    VariacaoTamanho,
)

from ._ilustracoes import gerar_imagem

Usuario = get_user_model()

# ---------------------------------------------------------------------------
# Catálogo de fios do ateliê
# ---------------------------------------------------------------------------
CORES = [
    # (nome, hex, textura, custo, dias, estoque)
    ("Lilás Pastel", "#C9A7EB", "liso", "0.00", 0, 14),
    ("Lavanda Suave", "#E6D9F5", "liso", "0.00", 0, 11),
    ("Roxo Uva", "#9B6FD1", "liso", "0.00", 0, 8),
    ("Rosa Bebê", "#F7C9DE", "liso", "0.00", 0, 16),
    ("Rosa Chiclete", "#F49AC1", "liso", "0.00", 0, 7),
    ("Off-White", "#FBF6EF", "liso", "0.00", 0, 20),
    ("Areia", "#E8D9C5", "liso", "0.00", 0, 9),
    ("Verde Menta", "#C8F0DE", "liso", "0.00", 0, 10),
    ("Azul Nuvem", "#C3DEF7", "liso", "0.00", 0, 12),
    ("Amarelo Manteiga", "#FBE7A8", "liso", "0.00", 0, 6),
    ("Terracota", "#E2A28A", "liso", "0.00", 0, 5),
    ("Cinza Perolado", "#D9D3DD", "liso", "0.00", 0, 8),
    ("Lilás Pelúcia", "#D4B8F0", "peludo", "12.00", 2, 4),
    ("Rosa Pelúcia", "#F8CFE0", "peludo", "12.00", 2, 3),
    ("Branco Pelúcia", "#FFFFFF", "peludo", "12.00", 2, 2),
    ("Prata Metalizado", "#CFD3DE", "metalizado", "18.00", 3, 2),
    ("Dourado Metalizado", "#E8CE9A", "metalizado", "18.00", 3, 1),
    ("Lilás Brilho", "#D8B5F5", "brilho", "9.00", 1, 5),
    ("Mesclado Algodão-Doce", "#EBC8E8", "mesclado", "7.00", 1, 4),
]

CATEGORIAS = [
    ("Amigurumis", "🐰", "Bichinhos e bonequinhos de crochê, feitos ponto a ponto."),
    ("Bolsas e Necessaires", "👜", "Para levar suas coisinhas com estilo artesanal."),
    ("Tapetes", "🧺", "Tapetes redondos e retangulares para aquecer a casa."),
    ("Decoração", "🏡", "Cestos, porta-treco e enfeites para o seu cantinho."),
    ("Acessórios", "🎀", "Chaveiros, laços, presilhas e mimos pequenininhos."),
    ("Roupinhas", "👕", "Tops, ponchos e casaquinhos feitos sob medida."),
]


class Command(BaseCommand):
    help = "Cria um ateliê de demonstração completo (catálogo, 3D, cupons, usuários)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--limpar",
            action="store_true",
            help="Apaga o catálogo de demonstração antes de recriar.",
        )

    @transaction.atomic
    def handle(self, *args, **opcoes):
        if opcoes["limpar"]:
            self.stdout.write("Limpando dados anteriores…")
            Avaliacao.objects.all().delete()
            ImagemProduto.objects.all().delete()
            ParteCorDisponivel.objects.all().delete()
            ParteProduto.objects.all().delete()
            VariacaoTamanho.objects.all().delete()
            Produto.objects.all().delete()
            Categoria.objects.all().delete()
            Cor.objects.all().delete()
            Depoimento.objects.all().delete()
            Cupom.objects.all().delete()

        cores = self._criar_cores()
        categorias = self._criar_categorias()
        self._criar_produtos(categorias, cores)
        self._criar_cupons()
        self._criar_depoimentos()
        usuarios = self._criar_usuarios()
        self._criar_avaliacoes(usuarios)

        self.stdout.write(self.style.SUCCESS("\n🧶 Ateliê de demonstração pronto!\n"))
        self.stdout.write(f"  Categorias: {Categoria.objects.count()}")
        self.stdout.write(f"  Cores/fios: {Cor.objects.count()}")
        self.stdout.write(f"  Peças:      {Produto.objects.count()}")
        self.stdout.write(f"  Partes 3D:  {ParteProduto.objects.count()}")
        self.stdout.write("\n  Admin:   http://127.0.0.1:8000/admin/  (artesa / croche123)")
        self.stdout.write("  Cliente: maria / croche123\n")

    # -----------------------------------------------------------------
    def _criar_cores(self) -> dict[str, Cor]:
        cores = {}
        for ordem, (nome, hexa, textura, custo, dias, estoque) in enumerate(CORES):
            cor, _ = Cor.objects.update_or_create(
                nome=nome,
                defaults={
                    "hex": hexa,
                    "textura": textura,
                    "custo_adicional": Decimal(custo),
                    "dias_adicionais": dias,
                    "estoque_novelos": estoque,
                    "ordem": ordem,
                    "ativa": True,
                },
            )
            cores[nome] = cor
        self.stdout.write(f"  ✓ {len(cores)} cores de fio")
        return cores

    def _criar_categorias(self) -> dict[str, Categoria]:
        categorias = {}
        for ordem, (nome, emoji, descricao) in enumerate(CATEGORIAS):
            categoria, _ = Categoria.objects.update_or_create(
                nome=nome,
                defaults={"emoji": emoji, "descricao": descricao, "ordem": ordem},
            )
            categorias[nome] = categoria
        self.stdout.write(f"  ✓ {len(categorias)} categorias")
        return categorias

    # -----------------------------------------------------------------
    def _criar_produtos(self, categorias, cores):
        neutras = ["Off-White", "Areia", "Cinza Perolado", "Lavanda Suave"]
        pasteis = [
            "Lilás Pastel", "Rosa Bebê", "Verde Menta", "Azul Nuvem",
            "Amarelo Manteiga", "Off-White", "Lavanda Suave", "Rosa Chiclete",
        ]
        especiais = ["Lilás Pelúcia", "Rosa Pelúcia", "Branco Pelúcia", "Lilás Brilho"]
        metalicas = ["Prata Metalizado", "Dourado Metalizado"]

        definicoes = [
            {
                "nome": "Coelhinho Amigurumi Nina",
                "categoria": "Amigurumis",
                "modelo": "coelho-amigurumi",
                "ilustracao": "amigurumi",
                "preco": "119.90",
                "prazo": 12,
                "destaque": True,
                "observacao": ("24.00", 2),
                "curta": "O bichinho mais fofo do ateliê — escolha a cor de cada partezinha.",
                "descricao": (
                    "A Nina é feita em amigurumi, ponto por ponto, com fio de algodão macio "
                    "e enchimento antialérgico. Tem cerca de 22 cm no tamanho M e é segura "
                    "para bebês: os olhinhos são bordados, sem peças que possam soltar.\n\n"
                    "Você escolhe a cor do corpo, da cabeça, das orelhas, do focinho, das "
                    "patinhas e do laço — e pode até pedir um nome bordado na barriguinha."
                ),
                "partes": [
                    ("Corpo", "corpo", pasteis + especiais, True, False, "A cor principal da Nina"),
                    ("Cabeça", "cabeca", pasteis + especiais, True, False, "Combina lindo com o corpo"),
                    ("Orelhinhas", "orelhas", pasteis + ["Rosa Bebê"], True, False, "Aqui cabe um contraste"),
                    ("Focinho", "focinho", ["Rosa Bebê", "Off-White", "Rosa Chiclete", "Areia"], True, False, ""),
                    ("Patinhas", "patas", pasteis, True, False, ""),
                    ("Laço", "laco", pasteis + metalicas, False, True, "Pode tirar, se preferir sem"),
                ],
                "tamanhos": [
                    ("P", "16 cm — cabe na mão", "0.85", "-20.00", -2),
                    ("M", "22 cm — o clássico", "1.00", "0.00", 0),
                    ("G", "32 cm — de abraçar", "1.35", "45.00", 4),
                ],
            },
            {
                "nome": "Bolsa de Ombro Amora",
                "categoria": "Bolsas e Necessaires",
                "modelo": "bolsa-croche",
                "ilustracao": "bolsa",
                "preco": "189.90",
                "prazo": 15,
                "destaque": True,
                "promocional": "159.90",
                "curta": "Estruturada, com forro interno e alça reforçada.",
                "descricao": (
                    "Bolsa em ponto alto bem fechado, com forro interno de algodão e bolso "
                    "para o celular. A alça é reforçada com fio duplo, então aguenta o dia "
                    "todo sem deformar.\n\n"
                    "Escolha as cores do corpo, do fundo, da alça e da aba para montar a sua "
                    "combinação — o fio metalizado deixa a peça com um brilho lindo à noite."
                ),
                "partes": [
                    ("Corpo", "corpo", pasteis + neutras, True, False, "A cara da bolsa"),
                    ("Fundo", "fundo", neutras + ["Roxo Uva", "Terracota"], True, False, "Reforçado"),
                    ("Alça", "alca", neutras + metalicas, True, False, ""),
                    ("Aba", "detalhe", pasteis + metalicas, False, True, "Dá pra tirar e deixar clean"),
                ],
                "tamanhos": [
                    ("Média", "26 × 22 cm", "1.00", "0.00", 0),
                    ("Grande", "34 × 28 cm", "1.25", "40.00", 3),
                ],
            },
            {
                "nome": "Tapete Redondo Lua",
                "categoria": "Tapetes",
                "modelo": "tapete-redondo",
                "ilustracao": "tapete",
                "preco": "249.90",
                "prazo": 20,
                "destaque": True,
                "curta": "Três anéis de cor para deixar o cantinho aconchegante.",
                "descricao": (
                    "Tapete redondo em fio de malha, bem firme e fácil de lavar. Fica lindo ao "
                    "lado da cama, no quarto do bebê ou na entrada de casa.\n\n"
                    "São três faixas de cor — centro, anel do meio e borda — que você combina "
                    "como quiser. Dica: tons próximos deixam o resultado sofisticado; "
                    "contrastes deixam divertido!"
                ),
                "partes": [
                    ("Centro", "centro", pasteis + neutras, True, False, ""),
                    ("Anel do meio", "anel", pasteis + neutras, True, False, ""),
                    ("Borda", "borda", pasteis + neutras + ["Roxo Uva"], True, False, "A moldura do tapete"),
                ],
                "tamanhos": [
                    ("60 cm", "quarto ou lateral da cama", "0.8", "0.00", 0),
                    ("80 cm", "o mais pedido", "1.00", "70.00", 5),
                    ("1 metro", "sala e entrada", "1.3", "160.00", 10),
                ],
            },
            {
                "nome": "Cesto Organizador Nuvem",
                "categoria": "Decoração",
                "modelo": "cesto-organizador",
                "ilustracao": "cesto",
                "preco": "139.90",
                "prazo": 10,
                "curta": "Para guardar novelos, brinquedos ou o que você quiser esconder.",
                "descricao": (
                    "Cestinho em fio de malha com estrutura firme — fica em pé sozinho, mesmo "
                    "vazio. Perfeito para organizar brinquedos, roupinhas de bebê ou os seus "
                    "próprios novelos.\n\n"
                    "Escolha a cor do corpo, da borda e das alças laterais."
                ),
                "partes": [
                    ("Corpo", "corpo", pasteis + neutras, True, False, ""),
                    ("Borda", "borda", pasteis + neutras + ["Roxo Uva"], True, False, ""),
                    ("Alças", "alcas", neutras + pasteis, False, True, "Sem alça também fica lindo"),
                ],
                "tamanhos": [
                    ("P", "18 × 15 cm", "0.8", "0.00", 0),
                    ("M", "24 × 22 cm", "1.00", "35.00", 2),
                ],
            },
            {
                "nome": "Chaveiro Coraçãozinho",
                "categoria": "Acessórios",
                "modelo": "chaveiro-coracao",
                "ilustracao": "plano",
                "preco": "24.90",
                "prazo": 3,
                "pronta_entrega": True,
                "curta": "Um mimo pequenininho para a bolsa ou a mochila.",
                "descricao": (
                    "Coraçãozinho de crochê de 6 cm com argola metálica, feito em fio "
                    "de algodão bem fechadinho.\n\n"
                    "É rapidinho de fazer, então sai do ateliê em poucos dias — escolha "
                    "a cor do coração e o acabamento da argola."
                ),
                "partes": [
                    ("Coração", "coracao", pasteis + especiais, True, False, "A estrela do chaveiro"),
                    ("Argola", "argola", metalicas + neutras, True, False, "Prata ou dourado"),
                ],
            },
            {
                "nome": "Porta-copos Florzinha (jogo com 4)",
                "categoria": "Decoração",
                "modelo": "porta-copos-flor",
                "ilustracao": "plano",
                "preco": "59.90",
                "prazo": 5,
                "pronta_entrega": True,
                "curta": "Jogo com quatro florzinhas em tons pastel.",
                "descricao": (
                    "Quatro porta-copos em formato de florzinha, feitos em fio de "
                    "algodão. Laváveis à mão e resistentes ao calor da xícara.\n\n"
                    "Escolha a cor das pétalas e do miolo — as quatro unidades saem "
                    "na mesma combinação."
                ),
                "partes": [
                    ("Pétalas", "petalas", pasteis + neutras, True, False, "Seis pétalas"),
                    ("Miolo", "miolo", pasteis + ["Amarelo Manteiga", "Terracota"], True, False, ""),
                ],
            },
            {
                "nome": "Manta Nuvem para Bebê",
                "categoria": "Roupinhas",
                "modelo": "manta-bebe",
                "ilustracao": "plano",
                "preco": "329.90",
                "prazo": 25,
                "curta": "Mantinha em fio pelúcia, macia como um abraço.",
                "descricao": (
                    "Manta de 80 × 100 cm em fio pelúcia antialérgico, super macia — "
                    "daquelas que o bebê não larga mais.\n\n"
                    "Monte a sua escolhendo a cor do corpo da manta, do barrado e das "
                    "franjinhas das pontas. Se preferir sem franja, é só desmarcar."
                ),
                "partes": [
                    ("Manta", "manta", especiais + pasteis, True, False, "O corpo da mantinha"),
                    ("Barrado", "barrado", pasteis + neutras, True, False, "A moldura"),
                    ("Franja", "franja", neutras + pasteis, False, True, "Pode ficar sem"),
                ],
                "tamanhos": [
                    ("Berço", "80 × 100 cm", "1.00", "0.00", 0),
                    ("Solteiro", "1,40 × 1,90 m", "1.30", "290.00", 15),
                ],
            },
        ]

        for definicao in definicoes:
            self._criar_produto(definicao, categorias, cores)

        self.stdout.write(f"  ✓ {len(definicoes)} peças no catálogo")

    def _criar_produto(self, definicao, categorias, cores):
        produto, _ = Produto.objects.update_or_create(
            nome=definicao["nome"],
            defaults={
                "categoria": categorias[definicao["categoria"]],
                "descricao": definicao["descricao"],
                "descricao_curta": definicao["curta"],
                "preco_base": Decimal(definicao["preco"]),
                "preco_promocional": (
                    Decimal(definicao["promocional"]) if definicao.get("promocional") else None
                ),
                "prazo_base_dias": definicao["prazo"],
                "personalizavel": bool(definicao.get("modelo")),
                "pronta_entrega": definicao.get("pronta_entrega", False),
                "destaque": definicao.get("destaque", False),
                "permite_observacao": bool(definicao.get("observacao")),
                "acrescimo_observacao": Decimal(definicao.get("observacao", ("0.00", 0))[0]),
                "dias_observacao": definicao.get("observacao", ("0.00", 0))[1],
                "ativo": True,
                "meta_titulo": f"{definicao['nome']} — crochê personalizado",
                "meta_descricao": definicao["curta"],
            },
        )

        # Modelo 3D gerado na hora. Sempre refeito: o gerador evolui e o arquivo
        # antigo ficaria defasado (é dado de demonstração, não upload da artesã).
        if modelo := definicao.get("modelo"):
            if produto.modelo_3d:
                produto.modelo_3d.delete(save=False)
            dados = MODELOS_DEMONSTRACAO[modelo]()
            produto.modelo_3d.save(f"{modelo}.glb", ContentFile(dados), save=False)

        # Ilustrações de vitrine
        if not produto.imagem_principal:
            paleta = ["#C9A7EB", "#E6D9F5", "#F7C9DE"]
            imagem = gerar_imagem(definicao["ilustracao"], paleta, semente=produto.pk or 1)
            buffer = io.BytesIO()
            imagem.save(buffer, format="JPEG", quality=88)
            produto.imagem_principal.save(
                f"{produto.slug or definicao['ilustracao']}.jpg",
                ContentFile(buffer.getvalue()),
                save=False,
            )
        produto.save()

        if not produto.imagens.exists():
            for indice, paleta in enumerate(
                [["#F7C9DE", "#FBE7A8", "#C8F0DE"], ["#C3DEF7", "#E6D9F5", "#9B6FD1"]]
            ):
                imagem = gerar_imagem(definicao["ilustracao"], paleta, semente=indice + 7)
                buffer = io.BytesIO()
                imagem.save(buffer, format="JPEG", quality=86)
                ImagemProduto.objects.create(
                    produto=produto,
                    legenda=f"Outra combinação da {produto.nome}",
                    ordem=indice,
                    imagem=ContentFile(buffer.getvalue(), name=f"{produto.slug}-{indice}.jpg"),
                )

        # Partes personalizáveis e cores liberadas
        for ordem, (nome, mesh, nomes_cores, obrigatoria, removivel, dica) in enumerate(
            definicao.get("partes", [])
        ):
            parte, _ = ParteProduto.objects.update_or_create(
                produto=produto,
                mesh_id_no_modelo=mesh,
                defaults={
                    "nome_parte": nome,
                    "obrigatoria": obrigatoria,
                    "permite_remover": removivel,
                    "descricao": dica,
                    "ordem": ordem,
                },
            )
            for indice, nome_cor in enumerate(dict.fromkeys(nomes_cores)):
                ParteCorDisponivel.objects.update_or_create(
                    parte=parte,
                    cor=cores[nome_cor],
                    defaults={"padrao": indice == 0, "ordem": indice},
                )

        # Tamanhos
        for ordem, (tamanho, medidas, escala, acrescimo, dias) in enumerate(
            definicao.get("tamanhos", [])
        ):
            VariacaoTamanho.objects.update_or_create(
                produto=produto,
                tamanho=tamanho,
                defaults={
                    "descricao": medidas,
                    "fator_escala": Decimal(escala),
                    "acrescimo_preco": max(Decimal(acrescimo), Decimal("0.00")),
                    "acrescimo_dias": max(dias, 0),
                    "padrao": ordem == min(1, len(definicao["tamanhos"]) - 1),
                    "ordem": ordem,
                },
            )

    # -----------------------------------------------------------------
    def _criar_cupons(self):
        agora = timezone.now()
        dados = [
            ("BEMVINDA10", "10% na primeira compra", "percentual", "10.00", "0.00", 60),
            ("FRETEGRATIS", "Frete grátis em qualquer valor", "frete_gratis", "0.00", "0.00", 30),
            ("AMIGURUMI25", "R$ 25 off acima de R$ 200", "fixo", "25.00", "200.00", 45),
        ]
        for codigo, descricao, tipo, valor, minimo, dias in dados:
            Cupom.objects.update_or_create(
                codigo=codigo,
                defaults={
                    "descricao": descricao,
                    "tipo_desconto": tipo,
                    "valor": Decimal(valor),
                    "valor_minimo": Decimal(minimo),
                    "validade_inicio": agora - timedelta(days=1),
                    "validade_fim": agora + timedelta(days=dias),
                    "uso_maximo": 0,
                    "ativo": True,
                },
            )
        self.stdout.write("  ✓ 3 cupons")

    def _criar_depoimentos(self):
        dados = [
            ("Camila R.", "Curitiba, PR",
             "Escolhi as cores exatas do quarto da minha filha e ficou idêntico ao 3D. Chorei quando abri a caixinha!", 5),
            ("Bruno M.", "São Paulo, SP",
             "Comprei a bolsa para presentear minha mãe. O acabamento é impecável e o prazo foi cumprido certinho.", 5),
            ("Larissa P.", "Recife, PE",
             "Girar o coelhinho na tela antes de comprar foi o que me convenceu. Chegou igualzinho 💜", 5),
            ("Ana Beatriz", "Belo Horizonte, MG",
             "O tapete deixou minha sala com outra cara. Combinei tons de lilás e ficou um sonho.", 5),
            ("Juliana T.", "Porto Alegre, RS",
             "Atendimento super atencioso no WhatsApp, me ajudaram a escolher as cores.", 4),
            ("Marcos V.", "Salvador, BA",
             "Cesto firme, bonito e do tamanho certo. Já quero outro.", 5),
        ]
        for ordem, (nome, cidade, texto, nota) in enumerate(dados):
            Depoimento.objects.update_or_create(
                nome=nome,
                defaults={"cidade": cidade, "texto": texto, "nota": nota, "ordem": ordem},
            )
        self.stdout.write("  ✓ 6 depoimentos")

    # -----------------------------------------------------------------
    def _criar_usuarios(self):
        artesa, criada = Usuario.objects.get_or_create(
            username="artesa",
            defaults={
                "email": "artesa@vitylinhas.com.br",
                "first_name": "Vitória",
                "last_name": "Linhas",
                "tipo": Usuario.Tipo.ADMIN,
                "is_staff": True,
                "is_superuser": True,
            },
        )
        if criada:
            artesa.set_password("croche123")
            artesa.save()

        cliente, criada = Usuario.objects.get_or_create(
            username="maria",
            defaults={
                "email": "maria@exemplo.com",
                "first_name": "Maria",
                "last_name": "Souza",
                "telefone": "(11) 98888-7777",
            },
        )
        if criada:
            cliente.set_password("croche123")
            cliente.save()

        Endereco.objects.get_or_create(
            usuario=cliente,
            cep="01310-100",
            numero="1000",
            defaults={
                "apelido": "Casa",
                "destinatario": "Maria Souza",
                "rua": "Avenida Paulista",
                "bairro": "Bela Vista",
                "cidade": "São Paulo",
                "estado": "SP",
                "principal": True,
            },
        )
        self.stdout.write("  ✓ usuários de teste (artesa / maria)")
        return {"artesa": artesa, "cliente": cliente}

    def _criar_avaliacoes(self, usuarios):
        cliente = usuarios["cliente"]
        for produto in Produto.objects.filter(destaque=True)[:3]:
            Avaliacao.objects.update_or_create(
                produto=produto,
                usuario=cliente,
                defaults={
                    "nota": 5,
                    "comentario": (
                        "Ficou exatamente como no visualizador 3D! O acabamento é "
                        "caprichadíssimo e o fio é macio demais."
                    ),
                    "aprovada": True,
                },
            )
        self.stdout.write("  ✓ avaliações de exemplo")
