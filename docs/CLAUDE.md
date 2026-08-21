# CLAUDE.md

Orientações para o Claude Code trabalhar neste repositório. O contexto completo de produto está em `docs/especificacao-site-croche.md`; aqui ficam apenas as convenções técnicas de execução.

## 1. Visão geral

E-commerce de peças de crochê feitas sob encomenda, com personalização de cor em visualizador 3D interativo (rotação, zoom) na página de produto.

- **Admin:** cadastra peças, define as partes personalizáveis de cada peça, sobe o modelo 3D e vincula as cores disponíveis por parte.
- **Cliente:** navega no catálogo, escolhe a cor de cada parte vendo o resultado em 3D em tempo real, adiciona ao carrinho e compra.

Estética do site: fofa/artesanal, paleta pastel em tons de lilás (hex na seção 2 da especificação).

## 2. Stack (fixa — não alterar sem pedido explícito)

| Camada | Escolha |
|---|---|
| Framework | Django, padrão **MVT** (Model-View-Template) |
| Banco | **SQLite** nativo (`db.sqlite3` na raiz) |
| Templates | Django Templates, com herança a partir de `base.html` |
| CSS | Tailwind CSS |
| JS | JavaScript puro (sem bundler, sem framework) |
| 3D | Three.js, carregado como estático em `static/js/viewer3d.js` |
| Auth | `django.contrib.auth` nativo |
| Admin | Django Admin customizado (`ModelAdmin` + inlines) |
| Python / Django | Python 3.11+ / Django 5.x estável |

## 3. Estrutura de pastas

```
projeto_croche/
├── manage.py
├── db.sqlite3
├── requirements.txt
├── CLAUDE.md
├── docs/
│   └── especificacao-site-croche.md
├── projeto_croche/            # settings.py, urls.py raiz, wsgi.py, asgi.py
├── contas/                    # Usuario (AbstractUser), Endereco, login/cadastro
├── catalogo/                  # Produto, Categoria, Avaliacao
├── personalizacao/            # ParteProduto, Cor, VariacaoTamanho, PersonalizacaoSalva, services.py
├── pedidos/                   # Carrinho, CarrinhoItem, Pedido, PedidoItem, Cupom
├── static/
│   ├── css/
│   └── js/
│       └── viewer3d.js
├── templates/
│   └── base.html              # header, footer, blocos comuns
└── media/                     # uploads: modelos .glb, fotos de produto, amostras de cor
```

Cada app segue a estrutura padrão do Django (`models.py`, `views.py`, `urls.py`, `admin.py`, `forms.py`) e mantém seus templates em `<app>/templates/<app>/`.

## 4. Modelos — regras invioláveis

Detalhamento completo na seção 8 da especificação. Independentemente disso, sempre valem:

- `Usuario` **estende `AbstractUser`** (app `contas`). Nunca reimplementar hash de senha, login ou recuperação de senha na mão.
- A personalização escolhida pelo cliente é salva como **`JSONField`** (`configuracao_json`) em `PersonalizacaoSalva`, `CarrinhoItem` e `PedidoItem`. Não normalizar isso em tabelas por combinação de cor.
- `PedidoItem` guarda o **snapshot** da configuração e o preço praticado no momento da compra — mudanças posteriores em `Produto` ou `Cor` não podem alterar pedidos já feitos.
- Toda `ForeignKey` declara `related_name` explícito e `on_delete` consciente: `PROTECT` para o que já virou pedido, `CASCADE` para dados dependentes do produto.
- Arquivos (modelos `.glb`, fotos, amostras de cor) usam `FileField`/`ImageField` apontando para `MEDIA_ROOT`.

## 5. Convenções de código

- **Idioma:** nomes de apps, models, campos, URLs, variáveis e comentários em **português** (`Produto`, `Pedido`, `configuracao_json`, `/produto/<slug>/`).
- **Views:** Class-Based Views (`ListView`, `DetailView`, `CreateView`) para CRUD simples; function-based views para lógica específica (checkout, cálculo dinâmico de preço).
- **Lógica de negócio:** cálculo de preço e prazo com base na personalização vive em `personalizacao/services.py`, como funções puras e testáveis — nunca dentro de templates ou espalhada em views.
- **Formulários:** `ModelForm` sempre que houver model correspondente.
- **Dependências:** não adicionar bibliotecas novas (Python ou JS) sem necessidade clara; preferir recursos nativos do Django.
- **Migrations:** commitar sempre junto com a alteração do model.

## 6. Visualizador 3D — regras específicas

- Implementado em `static/js/viewer3d.js`, JavaScript puro com Three.js. Um módulo, inicializado na página de produto.
- Os dados da peça (partes, cores disponíveis, preços, prazos) são injetados no template com `{{ produto_data|json_script:"produto-data" }}` e lidos pelo JS. Não criar endpoint de API dedicado a menos que solicitado.
- Obrigatórios no visualizador: rotação por drag, zoom (scroll e pinch), botão de resetar visão, iluminação suave e fundo lilás claro.
- Clicar em uma cor troca o material do mesh correspondente **em tempo real**, sem reload.
- Selecionar uma parte no painel destaca essa parte no modelo 3D.
- Preço e prazo são recalculados no cliente conforme as escolhas, mas **revalidados no servidor** antes de gravar no carrinho/pedido — nunca confiar no preço vindo do navegador.
- Fallback obrigatório: se o dispositivo não suportar WebGL, exibir galeria 2D com aviso amigável.

## 7. Comandos

```bash
# ambiente
python -m venv venv
source venv/bin/activate            # Windows: venv\Scripts\activate
pip install -r requirements.txt

# banco
python manage.py makemigrations
python manage.py migrate

# rodar
python manage.py runserver

# admin
python manage.py createsuperuser

# testes
python manage.py test
```

## 8. O que NÃO fazer

- Não adicionar React, Vue, Next.js ou qualquer SPA framework.
- Não trocar SQLite por outro banco sem pedido explícito.
- Não criar app de API REST/GraphQL separado. Chamadas assíncronas usam `fetch` contra views Django que retornam `JsonResponse` quando necessário.
- Não reimplementar autenticação, sessões ou CSRF manualmente.
- Não confiar em preço, prazo ou configuração enviados pelo cliente sem revalidar no servidor.

## 9. Referência de produto

Paleta de cores, mapa de páginas, fluxo de compra completo, requisitos do painel admin e roadmap de fases: `docs/especificacao-site-croche.md`.
