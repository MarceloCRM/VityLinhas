# 🧶 Vity Linhas — e-commerce de crochê personalizável em 3D

Loja virtual de peças de crochê feitas sob encomenda, onde o cliente escolhe a
cor de **cada parte** da peça e vê o resultado num **visualizador 3D interativo**
antes de comprar.

Django 5 (MVT) · SQLite · Django Templates + Tailwind · JavaScript puro + Three.js

---

## Como rodar

```bash
# 1. ambiente
python -m venv venv
venv\Scripts\activate          # Linux/macOS: source venv/bin/activate
pip install -r requirements.txt

# 2. banco
python manage.py migrate

# 3. ateliê de demonstração (catálogo, cores, modelos 3D, cupons, usuários)
python manage.py criar_dados_exemplo

# 4. rodar
python manage.py runserver
```

Acesse http://127.0.0.1:8000/

| Perfil | Usuário | Senha |
|---|---|---|
| Ateliê (admin) | `artesa` | `croche123` |
| Cliente | `maria` | `croche123` |

O comando `criar_dados_exemplo` aceita `--limpar` para recomeçar do zero. Os
modelos `.glb` de demonstração são **gerados por código** (`personalizacao/glb.py`),
então não há binários no repositório.

### Testes

```bash
python manage.py test          # 81 testes
```

---

## Estrutura

```
projeto_croche/       settings, urls raiz, wsgi/asgi
contas/               Usuario (AbstractUser), Endereco, login/cadastro/senha
catalogo/             Categoria, Produto, ImagemProduto, Avaliacao, Favorito, Depoimento
personalizacao/       Cor, ParteProduto, ParteCorDisponivel, VariacaoTamanho,
                      PersonalizacaoSalva, services.py (regras), glb.py (gerador 3D)
pedidos/              Carrinho, CarrinhoItem, Cupom, Pedido, PedidoItem, HistoricoStatus
templates/            base.html, parciais, ficha de produção do admin
static/css|js/        estilo.css, site.js, personalizacao.js, viewer3d.js, vendor/three
media/                uploads: modelos .glb, fotos, amostras de fio
```

---

## O visualizador 3D

`static/js/viewer3d.js` é um módulo ES em JavaScript puro sobre Three.js
(vendorizado em `static/js/vendor/`, resolvido por `importmap` — sem bundler).

Os dados da peça chegam ao navegador por `{{ produto_data|json_script:"produto-data" }}`,
sem endpoint de API dedicado. O módulo expõe `window.VisualizadorCroche`:

| Método | O que faz |
|---|---|
| `aplicarCor(mesh, hex, rugosidade)` | troca o material da parte em tempo real |
| `definirVisibilidade(mesh, bool)` | some/mostra uma parte opcional (ex.: laço) |
| `destacarParte(mesh)` | realça no modelo a parte selecionada no painel |
| `definirEscala(fator)` | aplica o `fator_escala` da variação de tamanho |
| `resetarVisao()` / `alternarGiroAutomatico()` | controles de câmera |
| `aplicarConfiguracao(snapshot)` | aplica uma personalização salva de uma vez |

Rotação por arraste, zoom por scroll/pinça, iluminação de estúdio suave, fundo
lilás claro e **fallback de galeria 2D** quando o dispositivo não tem WebGL.

O painel (`static/js/personalizacao.js`) monta as bolinhas de fio a partir do
mesmo JSON, calcula preço/prazo localmente para dar resposta instantânea e
conversa com o visualizador.

### Como o admin liga um modelo 3D a uma peça

1. Cadastra o Produto e sobe o `.glb` em **Personalização 3D → modelo 3D**.
2. Em **Partes personalizáveis**, cria uma parte por mesh, preenchendo
   `mesh_id_no_modelo` com o **nome exato do mesh dentro do arquivo**
   (ex.: `corpo`, `orelhas`, `laco`).
3. Abre a parte e vincula as cores liberadas, marcando uma como padrão.
4. Usa **“Abrir no visualizador 3D →”** para conferir antes de publicar.

O `viewer3d.js` casa a parte com o mesh por nome do mesh, do material ou do node
pai — comparando sem acento e sem diferenciar maiúsculas.

---

## Preço e prazo: o servidor é a fonte da verdade

O navegador calcula preço e prazo só para dar retorno imediato. **Nada vindo do
cliente é aceito**: `personalizacao/services.py::calcular_personalizacao()`
revalida tudo e devolve o snapshot autoritativo. Ele roda:

- ao recalcular no painel (`POST /personalizar/<slug>/calcular/`, com debounce);
- ao salvar a personalização;
- ao adicionar no carrinho;
- ao abrir o carrinho e de novo no checkout (`revalidar_carrinho`), avisando o
  cliente se um preço mudou ou uma cor saiu de linha.

Regras que ele aplica: parte obrigatória precisa de cor; a cor precisa estar
liberada **para aquela parte**; parte obrigatória não pode ser removida; parte
opcional sem escolha sai na cor padrão; observação/bordado só onde a peça
permite e dentro do limite de caracteres.

O snapshot gravado guarda nome e hex da cor, nome da parte e o mesh —
`PedidoItem` fica imune a mudanças posteriores no cadastro.

---

## Painel do ateliê (Django Admin)

- **Produtos** com partes, cores, tamanhos e imagens como inlines; miniatura,
  preço com promoção e atalho para pré-visualizar em 3D.
- **Cores/fios** com amostra circular na listagem e alerta de estoque baixo.
- **Pedidos** com badge de status colorido, ações em massa para mudar de etapa,
  histórico automático, exportação CSV e a **ficha de produção imprimível**
  (`/admin/pedidos/pedido/<id>/ficha/`) com as cores exatas de cada parte.

---

## O que está simulado

Estes pontos ficaram com implementação local, prontos para plugar o serviço real:

- **Pagamento** — o checkout registra o pedido direto, sem gateway. A integração
  (Pix/cartão/boleto) entra em `pedidos/views.py::checkout`.
- **Frete** — tabela própria simplificada por região do CEP
  (`pedidos/views.py::calcular_frete`), no lugar de Correios/Melhor Envio.
- **Notificações** — e-mail via `django.core.mail` com backend de console em
  desenvolvimento; WhatsApp ainda não integrado.
- **Login social (Google)** — não incluído; entraria via `django-allauth`.
- **Tailwind** — carregado pelo CDN de desenvolvimento (`cdn.tailwindcss.com`),
  como manda a arquitetura sem bundler. Para produção, gerar o CSS compilado.

---

## Antes de publicar

- Definir `DJANGO_SECRET_KEY`, `DJANGO_DEBUG=0` e `DJANGO_ALLOWED_HOSTS`.
- `python manage.py collectstatic`.
- Servir `MEDIA_ROOT` pelo servidor web (em produção o Django não serve mídia).
- Trocar o `EMAIL_BACKEND` de console por SMTP real.
