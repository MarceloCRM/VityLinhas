# Especificação Completa — E-commerce de Peças de Crochê Personalizáveis

**Nome de trabalho do projeto:** _(a definir — sugestão: "Amora Crochê", "Fio de Lilás", "Nó & Cor")_
**Tipo de produto:** Loja virtual (e-commerce) com sistema de personalização 3D de peças de crochê feitas sob encomenda.
**Versão do documento:** 1.0

---

## 1. Visão Geral do Projeto

O site é uma loja virtual especializada em peças de crochê (amigurumis, bolsas, tapetes, roupas, acessórios, decoração etc.), com um diferencial central: **o cliente pode montar e personalizar a peça antes de comprar**, escolhendo cores e variações, e visualizando o resultado em um **modelo 3D interativo** (rotação, zoom e movimentação da câmera) antes de finalizar o pedido.

O fluxo tem dois lados:

- **Admin (loja/artesã):** cadastra os modelos de peças, define quais partes são personalizáveis, sobe os modelos 3D correspondentes, define as cores/materiais disponíveis para cada parte, define preços, prazos e regras de estoque/produção.
- **Cliente:** navega pelo catálogo, escolhe uma peça, personaliza cor por cor (ou variação por variação) vendo o resultado atualizado em tempo real no visualizador 3D, adiciona ao carrinho e finaliza a compra.

---

## 2. Identidade Visual e Design

### 2.1 Conceito
Estética **fofa (kawaii/artesanal)**, aconchegante e "feita à mão", transmitindo delicadeza, carinho e qualidade artesanal. Deve parecer um ateliê digital, não uma loja genérica.

### 2.2 Paleta de Cores (tons pastel de lilás)

| Uso | Cor | Hex sugerido |
|---|---|---|
| Cor primária (marca, botões principais) | Lilás pastel | `#C9A7EB` |
| Cor primária escura (hover, textos de destaque) | Lilás médio | `#9B6FD1` |
| Cor secundária | Lavanda suave | `#E6D9F5` |
| Fundo geral | Branco lilás (quase branco) | `#FBF8FE` |
| Fundo de cards/seções | Lilás muito claro | `#F1E9FB` |
| Cor de apoio/contraste quente | Rosa pastel | `#F7C9DE` |
| Cor de apoio/contraste frio | Verde-menta pastel | `#C8F0DE` |
| Texto principal | Roxo acinzentado escuro | `#4A3B5C` |
| Texto secundário | Cinza lilás | `#8A7A99` |
| Sucesso | Verde pastel | `#B8E6C9` |
| Alerta/erro | Vermelho pastel | `#F5B8C4` |

### 2.3 Tipografia
- **Títulos/logo:** fonte arredondada e amigável, com leve toque manuscrito (ex.: "Baloo 2", "Fredoka", "Quicksand" ou "Poppins Rounded").
- **Corpo de texto:** fonte legível e neutra (ex.: "Nunito", "Poppins", "Inter") para não competir com os títulos.
- Cantos arredondados em praticamente todos os elementos (botões, cards, inputs, imagens) — `border-radius` generoso (12–24px).

### 2.4 Elementos gráficos
- Ícones com traço fino e arredondado (novelo de lã, agulha de crochê, coração, laço).
- Ilustrações sutis de linhas de crochê/tricô como elementos decorativos de fundo (baixa opacidade).
- Micro-interações fofas: botões com leve "bounce" ao clicar, confete/coraçõezinhos ao adicionar ao carrinho, mascote (opcional) — ex. um novelinho de lã animado como guia do site.
- Sombras suaves e difusas (nunca duras), efeito "algodão doce".
- Fotografia de produto com fundo claro e neutro, complementada pelos renders 3D interativos.

### 2.5 Tom de voz
Caloroso, próximo, com leve informalidade ("Vamos montar sua peça?", "Escolha as corzinhas 💜"), sempre transmitindo cuidado artesanal.

---

## 3. Público-Alvo

- Pessoas que buscam presentes personalizados e artesanais.
- Colecionadores de amigurumis e decoração fofa.
- Pais/mães buscando brinquedos de crochê personalizados para crianças.
- Público interessado em moda/acessórios artesanais (bolsas, tops, ponchos).
- Compradores recorrentes de pequenos ateliês/artesãs independentes.

---

## 4. Mapa do Site (Páginas)

### 4.1 Área pública (cliente)
1. **Home** — destaques, categorias, peças em promoção, depoimentos, "como funciona a personalização".
2. **Catálogo/Loja** — listagem de peças com filtros (categoria, tamanho, faixa de preço, tempo de produção, personalizável ou não).
3. **Página de Produto** — descrição, galeria de fotos, **visualizador 3D com personalização**, seleção de variações, preço dinâmico, prazo estimado, botão "Adicionar ao carrinho".
4. **Carrinho**
5. **Checkout** (dados de entrega, frete, pagamento, revisão do pedido)
6. **Minha Conta** (dados pessoais, endereços, meus pedidos, minhas personalizações salvas, favoritos)
7. **Acompanhamento de Pedido** (status: recebido → em produção → em acabamento → enviado → entregue)
8. **Login / Cadastro / Recuperar senha**
9. **Sobre o Ateliê**
10. **Blog/Dicas** (opcional — cuidados com peças de crochê, inspirações)
11. **Contato/Suporte** (FAQ, WhatsApp, formulário)
12. **Política de Trocas, Privacidade e Termos de Uso**

### 4.2 Área administrativa (admin)
1. **Dashboard** — vendas, pedidos pendentes, pedidos em produção, alertas de estoque de fio.
2. **Cadastro de Peças (Produtos)** — nome, descrição, categoria, preço-base, tempo de produção, upload do modelo 3D.
3. **Cadastro de Partes Personalizáveis** — definição de quais partes do modelo 3D podem ter cor trocada (ex.: corpo, orelhas, laço, alça).
4. **Cadastro de Cores/Materiais** — nome da cor, código hex, textura (fio liso, fio peludo, etc.), custo adicional (se houver), imagem de amostra do fio.
5. **Regras de Combinação** — restringir combinações (ex.: parte X só aceita cores do grupo Y), variações de tamanho.
6. **Gestão de Pedidos** — visualizar peça configurada pelo cliente (incluindo preview 3D/imagem gerada), mudar status, imprimir "ficha de produção".
7. **Gestão de Estoque de Materiais** (opcional — controle de novelos de lã por cor).
8. **Gestão de Clientes**
9. **Cupons e Promoções**
10. **Relatórios** (peças mais vendidas, cores mais escolhidas, ticket médio, tempo médio de produção).
11. **Configurações da Loja** (frete, formas de pagamento, prazos padrão, textos institucionais).

---

## 5. Funcionalidades do Cliente (E-commerce Completo)

### 5.1 Catálogo e navegação
- Busca com autocomplete.
- Filtros por categoria, cor disponível, preço, tamanho, "pronta entrega" x "sob encomenda/personalizável".
- Ordenação (mais vendidos, menor/maior preço, lançamentos).

### 5.2 Conta do cliente
- Cadastro/login (e-mail/senha e login social — Google).
- Múltiplos endereços de entrega.
- Histórico de pedidos com status detalhado.
- Lista de desejos (favoritos).
- **Minhas personalizações salvas** — o cliente pode salvar uma combinação de cores/partes sem comprar na hora, para retomar depois ou compartilhar.

### 5.3 Carrinho e checkout
- Carrinho persistente (mesmo sem login, via sessão; sincroniza ao logar).
- Cada item do carrinho guarda a configuração 3D escolhida (partes + cores + tamanho) como um "snapshot" da personalização.
- Cálculo de frete (integração com Correios/transportadora ou tabela própria).
- Cupom de desconto.
- Múltiplas formas de pagamento: Pix, cartão de crédito (parcelamento), boleto — via gateway (ex. Mercado Pago, Pagar.me, Stripe).
- Confirmação por e-mail/WhatsApp com resumo da peça personalizada (incluindo imagem/render da configuração escolhida).

### 5.4 Avaliações e social proof
- Avaliação de produtos com fotos enviadas pelo cliente.
- Exibição de "peças personalizadas por outros clientes" como inspiração (com permissão).

### 5.5 Notificações
- E-mail/WhatsApp em cada mudança de status do pedido (especialmente relevante por ser produção artesanal, que leva tempo).

---

## 6. Funcionalidade Central: Personalização e Visualização 3D

Esta é a funcionalidade diferencial do site e deve ser tratada como o núcleo do produto.

### 6.1 Do lado do Admin — Cadastro da peça personalizável

Para cada peça "personalizável", o admin deve:

1. **Fazer upload do modelo 3D base** da peça (formato recomendado: `.glb`/`.gltf`, otimizado para web).
2. **Segmentar o modelo em "partes"** que correspondem a materiais/meshes distintos dentro do arquivo 3D (ex.: para um amigurumi de coelho → corpo, orelhas, focinho, laço, patas).
3. Para cada parte, **vincular uma lista de cores/fios disponíveis** (ex.: parte "corpo" aceita 12 cores de fio; parte "laço" aceita 6 cores).
4. Definir se a parte é **obrigatória** (o cliente precisa escolher) ou **opcional** (ex.: laço pode ser removido).
5. Definir **variações de tamanho** (P/M/G) quando aplicável, o que pode trocar o modelo 3D ou apenas a escala.
6. Definir **preço-base** e **acréscimos de preço** por cor especial (ex.: fio metalizado custa mais) ou por tamanho.
7. Definir **tempo estimado de produção** (pode variar conforme a complexidade da personalização escolhida).
8. Pré-visualizar a peça no mesmo visualizador que o cliente usará, para validar antes de publicar.

### 6.2 Do lado do Cliente — Montagem da peça

Na página do produto, o cliente vê o **visualizador 3D interativo** lado a lado (ou abaixo, em mobile) com o painel de personalização:

- **Visualizador 3D:**
  - Câmera orbital: o cliente pode **arrastar para rodar** a peça em qualquer direção.
  - **Zoom** (scroll ou pinça no touch).
  - **Pan/mover** a peça dentro do quadro (opcional).
  - Botão "resetar visão".
  - Iluminação de estúdio suave, fundo neutro (tom lilás claríssimo) para destacar a peça.
  - Atualização **em tempo real**: ao clicar em uma cor, a parte correspondente do modelo 3D muda instantaneamente de cor/textura.
  - Indicador de carregamento fofo enquanto o modelo carrega (ex. "Preparando seu fio... 🧶").

- **Painel de personalização (ao lado do visualizador):**
  - Lista das partes personalizáveis da peça (ex.: "Corpo", "Orelhas", "Laço").
  - Para cada parte, uma paleta de cores em formato de "bolinhas de fio" (swatches redondos, remetendo a novelos).
  - Ao clicar em uma parte, ela é destacada/realçada no modelo 3D (highlight), para o cliente saber exatamente o que está editando.
  - Seleção de tamanho (se aplicável).
  - Campo opcional de "nome/observação" (ex. bordado de nome, em peças que permitem).
  - Preço atualizado dinamicamente conforme as escolhas.
  - Prazo de produção atualizado dinamicamente.
  - Botão **"Salvar personalização"** (sem comprar) e botão **"Adicionar ao carrinho"**.

- **Compartilhamento:** opção de gerar um link/imagem da personalização para compartilhar (ex. "veja a bolsa que eu montei") — bom para marketing orgânico.

### 6.3 Snapshot da personalização
Cada configuração escolhida pelo cliente deve ser salva como um registro estruturado (ex. JSON), contendo:
```json
{
  "produto_id": "coelho-amigurumi-01",
  "tamanho": "M",
  "partes": [
    { "parte": "corpo", "cor_id": "lilas-pastel" },
    { "parte": "orelhas", "cor_id": "rosa-bebe" },
    { "parte": "laco", "cor_id": "off-white", "incluido": true }
  ],
  "observacao": "Bordar nome 'Alice'",
  "preco_calculado": 129.90,
  "prazo_estimado_dias": 12
}
```
Esse snapshot é o que vai para o carrinho, para o pedido, e para a "ficha de produção" que o admin usa para efetivamente fazer a peça.

### 6.4 Aspectos técnicos do visualizador 3D
- Renderização via **WebGL**, usando a biblioteca **Three.js** em JavaScript puro (carregada via `<script>`/arquivo estático dentro do template Django), sem necessidade de um framework de frontend separado — coerente com a arquitetura Django MVT (ver seção 10).
- O template do produto (`produto_detalhe.html`) renderiza o `<canvas>` do Three.js e o painel de personalização lado a lado; o JS do visualizador é um arquivo estático (`static/js/viewer3d.js`) incluído na página.
- Os dados da peça (partes personalizáveis, cores disponíveis, preços) são injetados no template pelo Django (via `{{ produto|json_script:"produto-data" }}` ou endpoint JSON próprio) e lidos pelo JavaScript para montar a interface e calcular preço/prazo no navegador, sem recarregar a página.
- Modelos otimizados (baixo número de polígonos, texturas comprimidas) para carregar rápido mesmo em celular.
- Troca de cor implementada preferencialmente via **troca de material/cor do mesh** (rápido) e, quando necessário, **troca de textura** (para simular textura de fio/lã).
- Fallback: caso o dispositivo do cliente não suporte WebGL, exibir uma galeria de imagens 2D pré-renderizadas para as combinações mais comuns, com aviso amigável.
- Compatível com desktop e mobile (controles touch para rotação/zoom).

---

## 7. Painel Administrativo — Detalhamento

| Módulo | Funcionalidades |
|---|---|
| Dashboard | Vendas do dia/mês, pedidos por status, produtos mais vendidos, cores mais escolhidas |
| Produtos | CRUD de peças, upload de modelo 3D, fotos, descrição, categoria, SEO (título/meta descrição) |
| Personalização | Cadastro de partes por produto, vínculo de cores por parte, regras de obrigatoriedade |
| Cores/Materiais | CRUD de cores/fios, hex, textura, custo adicional, imagem de amostra |
| Pedidos | Listagem com filtro por status, visualização da ficha de produção (com o snapshot 3D), impressão de etiqueta, atualização de status, histórico |
| Clientes | Listagem, histórico de compras, dados de contato |
| Cupons/Promoções | Criação de cupons (%, valor fixo, frete grátis), datas de validade |
| Relatórios | Exportação de dados (CSV), gráficos de desempenho |
| Configurações | Frete, formas de pagamento, prazos padrão, dados institucionais, textos legais |
| Usuários admin | Diferentes níveis de acesso (dono, produção, atendimento) |

---

## 8. Modelo de Dados (Entidades Principais)

As entidades abaixo devem ser implementadas como **models do Django** (`models.py`), organizados em apps (ex.: `contas`, `catalogo`, `personalizacao`, `pedidos`, `promocoes`). O ORM nativo do Django cuida da criação das tabelas via `migrations`, inclusive no SQLite.

- **Usuario** — pode estender o `AbstractUser` nativo do Django (`django.contrib.auth`), evitando reescrever autenticação/senha do zero. Campos extras: telefone, tipo [cliente/admin].
- **Endereco** (usuario `ForeignKey`, rua, numero, bairro, cidade, estado, cep, principal)
- **Produto** (nome, descricao, categoria `ForeignKey`, preco_base, prazo_base_dias, modelo_3d `FileField`, ativo, personalizavel)
- **Categoria** (nome, slug)
- **ParteProduto** (produto `ForeignKey`, nome_parte, mesh_id_no_modelo, obrigatoria)
- **Cor** (nome, hex, textura, custo_adicional, imagem_amostra `ImageField`)
- **ParteCorDisponivel** — tabela de relação N:N entre `ParteProduto` e `Cor` (via `ManyToManyField` ou modelo intermediário, se precisar de campos extras)
- **VariacaoTamanho** (produto `ForeignKey`, tamanho, fator_escala, acrescimo_preco)
- **PersonalizacaoSalva** (usuario `ForeignKey`, produto `ForeignKey`, configuracao_json `JSONField`, criado_em)
- **CarrinhoItem** (carrinho `ForeignKey`, produto `ForeignKey`, configuracao_json `JSONField`, preco_calculado, quantidade)
- **Pedido** (usuario `ForeignKey`, status, endereco_entrega `ForeignKey`, forma_pagamento, valor_total, frete, criado_em)
- **PedidoItem** (pedido `ForeignKey`, produto `ForeignKey`, configuracao_json `JSONField`, preco_unitario, quantidade, prazo_producao_dias)
- **Cupom** (codigo, tipo_desconto, valor, validade, uso_maximo)
- **Avaliacao** (produto `ForeignKey`, usuario `ForeignKey`, nota, comentario, fotos, criado_em)

> `configuracao_json` usa o campo nativo `JSONField` do Django (suportado no SQLite a partir do Django 3.1+) para guardar o snapshot da personalização (seção 6.3) sem precisar de tabelas extras para cada combinação possível.

---

## 9. Fluxo de Compra Completo (Passo a Passo)

1. Cliente navega no catálogo e abre uma peça.
2. Cliente escolhe cores de cada parte e tamanho, visualizando em 3D (rotacionando/aproximando).
3. Preço e prazo são recalculados em tempo real.
4. Cliente clica em "Adicionar ao carrinho" → snapshot da configuração é salvo no item do carrinho.
5. Cliente revisa o carrinho (pode repetir o processo para adicionar mais peças).
6. Cliente vai para o checkout: informa/confirma endereço, escolhe frete, escolhe forma de pagamento.
7. Pagamento é processado via gateway.
8. Pedido é criado com status **"Recebido"**; admin recebe notificação.
9. Admin acessa a ficha de produção do pedido (com a configuração exata: cores, tamanho, observações).
10. Status evolui: **Recebido → Em produção → Em acabamento → Enviado (com rastreio) → Entregue**.
11. Cliente acompanha cada mudança de status por e-mail/painel/WhatsApp.
12. Após entrega, cliente pode avaliar o produto.

---

## 10. Arquitetura Técnica

O projeto será construído em **Django, no padrão MVT (Model-View-Template)** — ou seja, um único projeto Django cuidando de backend e da renderização das páginas (sem API separada nem SPA de frontend), o que simplifica o desenvolvimento e a manutenção, especialmente para a fase inicial/MVP.

| Camada | Escolha | Observações |
|---|---|---|
| Framework | **Django (Python)** | Padrão MVT: Models (dados), Views (regras/controllers), Templates (HTML renderizado no servidor) |
| Banco de dados | **SQLite**, nativo do Django | Usado **desde o início do projeto**, sem servidor de banco separado — ideal para MVP e ambiente de desenvolvimento. Arquitetura preparada para, se necessário no futuro (alto volume de acessos simultâneos), trocar para PostgreSQL apenas ajustando a `DATABASE_URL`, já que o ORM do Django abstrai o banco |
| Templates | **Django Templates** | HTML com `{% %}` / `{{ }}`, herança de templates (`base.html`), reaproveitando blocos (header, footer, cards de produto) |
| Estilização | **Tailwind CSS** (ou CSS puro/Sass) | Aplicado diretamente nos templates Django, para implementar a paleta pastel e o design system fofo (seção 2) |
| Interatividade no navegador | **JavaScript puro** (+ Three.js para o visualizador 3D) | Sem framework de frontend (React/Vue); JS organizado em arquivos estáticos do Django (`static/js/`), usando `fetch` para pequenas chamadas assíncronas (ex.: recalcular frete, adicionar ao carrinho sem reload) |
| Renderização 3D | **Three.js**, carregado via CDN ou arquivo estático | Ver detalhes técnicos na seção 6.4 |
| Admin | **Django Admin** (nativo) | Pode ser usado como base do painel administrativo (seção 7), customizado com `ModelAdmin`, inlines (ex. partes/cores de um produto) e, se necessário, views próprias para telas mais visuais (ex. ficha de produção) |
| Autenticação | `django.contrib.auth` (nativo) | Login, cadastro, recuperação de senha prontos; login social (Google) via pacote como `django-allauth`, se desejado |
| Formulários | `Django Forms` / `ModelForms` | Validação de dados de checkout, cadastro, endereço etc. |
| Uploads/arquivos | `MEDIA_ROOT` do Django (local, em disco) | Armazena modelos 3D (`.glb`), fotos de produto e imagens de amostra de cor. Pode migrar para S3 (via `django-storages`) futuramente, se o volume crescer |
| Pagamentos | Integração via SDK/API do gateway (Mercado Pago, Pagar.me ou Stripe), chamada a partir de uma view Django | |
| Frete | Integração com Correios/Melhor Envio via requisições HTTP dentro de uma view/serviço Django | |
| Notificações | E-mail via `django.core.mail` (SMTP) + integração com WhatsApp Business API | |
| Hospedagem (fase inicial) | Um único servidor (ex. VPS simples, Railway, PythonAnywhere ou similar) rodando Django + SQLite | Simplicidade máxima para começar; sem necessidade de infraestrutura distribuída no MVP |

### 10.1 Por que Django MVT + SQLite para começar
- **Menos peças móveis:** um só projeto/linguagem (Python) cuida de banco, regras de negócio e páginas — sem precisar manter API + frontend separados.
- **SQLite não exige servidor de banco à parte:** é um arquivo (`db.sqlite3`) dentro do próprio projeto, o que acelera o desenvolvimento e simplifica o deploy inicial (ótimo para validar o MVP com poucos pedidos simultâneos).
- **Caminho de crescimento natural:** como o Django usa um ORM (não SQL cru), migrar para PostgreSQL no futuro — se o volume de pedidos/acessos exigir— é uma troca de configuração, não uma reescrita do sistema.
- **Django Admin acelera o painel do admin:** boa parte da seção 7 (CRUD de produtos, cores, pedidos) pode nascer do Django Admin customizado, evitando construir uma tela administrativa do zero logo de início.

---

## 11. Requisitos Não Funcionais

- **Responsividade total**, com atenção especial ao visualizador 3D em telas pequenas (controles touch, performance).
- **Performance:** modelos 3D otimizados (poucos MB), lazy loading de imagens e do visualizador.
- **Acessibilidade:** contraste adequado mesmo dentro da paleta pastel, alternativas em texto para quem não conseguir usar o 3D.
- **Segurança:** HTTPS, criptografia de senha, proteção contra fraude no pagamento, LGPD (dados dos clientes).
- **SEO:** URLs amigáveis, meta tags por produto, dados estruturados (schema.org/Product).
- **Escalabilidade:** suportar picos de acesso (datas comemorativas: Dia das Mães, Natal).

---

## 12. Roadmap de Desenvolvimento (Fases)

### Fase 1 — MVP
- Projeto Django estruturado em apps (`contas`, `catalogo`, `pedidos` etc.), banco **SQLite** já configurado (`db.sqlite3`).
- Catálogo, carrinho, checkout, pagamento, contas de usuário (templates Django + `django.contrib.auth`).
- Cadastro básico de produtos (sem 3D ainda) — apenas variações de cor via seleção simples com preview de imagem.
- Painel admin básico usando **Django Admin** customizado (produtos, pedidos, status).

### Fase 2 — Personalização 3D
- Upload e integração de modelos 3D.
- Visualizador com rotação/zoom.
- Troca de cor por parte em tempo real.
- Cálculo dinâmico de preço/prazo.

### Fase 3 — Refinamento e Engajamento
- Personalizações salvas, compartilhamento social.
- Avaliações com fotos, relatórios avançados no admin.
- Cupons, programas de fidelidade.
- Notificações via WhatsApp.

### Fase 4 — Otimizações
- Se o volume de acessos/pedidos justificar, avaliar migração do banco de **SQLite para PostgreSQL** (mudança de configuração no Django, sem reescrever o sistema).
- Melhorias de performance no visualizador 3D (compressão, cache).
- Testes A/B de conversão.
- Expansão para novas categorias de produtos personalizáveis.

---

## 13. Referências de Experiência (Inspiração)

- Configuradores 3D de tênis (Nike By You) e carros — pela lógica de "escolher parte → escolher cor → ver no modelo".
- Lojas de amigurumi/artesanato para o tom visual fofo e acolhedor.
