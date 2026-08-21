/**
 * personalizacao.js — painel de personalização da página de produto.
 *
 * Monta as bolinhas de fio, calcula preço/prazo no navegador para dar resposta
 * instantânea e conversa com o visualizador 3D (`window.VisualizadorCroche`).
 *
 * O preço mostrado aqui é só uma prévia: quem manda é o servidor
 * (`/personalizar/<slug>/calcular/`), consultado antes de qualquer compra.
 */
(function () {
  'use strict';

  const form = document.querySelector('[data-personalizacao]');
  const dadosBrutos = document.getElementById('produto-data');
  if (!form || !dadosBrutos) return;

  const produto = JSON.parse(dadosBrutos.textContent);
  const inicial = lerJSON('configuracao-inicial') || { partes: [], tamanho_id: null };

  const elementos = {
    partes: form.querySelector('[data-partes]'),
    tamanhos: form.querySelector('[data-tamanhos]'),
    blocoTamanhos: form.querySelector('[data-bloco-tamanhos]'),
    tamanhoDescricao: form.querySelector('[data-tamanho-descricao]'),
    preco: form.querySelector('[data-preco]'),
    prazo: form.querySelector('[data-prazo]'),
    erros: form.querySelector('[data-erros]'),
    config: form.querySelector('[data-config-input]'),
    observacao: form.querySelector('[data-observacao]'),
    quantidade: form.querySelector('[data-qtd]'),
    avisoSalvo: form.querySelector('[data-aviso-salvo]'),
    botaoAdicionar: form.querySelector('[data-adicionar]'),
  };

  // Estado: parte_id → { cor_id, incluido }
  const estado = {
    tamanhoId: inicial.tamanho_id,
    partes: new Map(),
    observacao: inicial.observacao || '',
    parteAtiva: null,
  };

  produto.partes.forEach((parte) => {
    const salva = (inicial.partes || []).find((p) => p.parte_id === parte.id);
    const padrao = parte.cores.find((c) => c.padrao) || parte.cores[0];
    estado.partes.set(parte.id, {
      corId: salva?.cor_id ?? padrao?.id ?? null,
      incluido: salva ? salva.incluido !== false : true,
    });
  });

  if (estado.tamanhoId == null && produto.tamanhos.length) {
    const padrao = produto.tamanhos.find((t) => t.padrao) || produto.tamanhos[0];
    estado.tamanhoId = padrao.id;
  }

  // -------------------------------------------------------------------------
  // Montagem do painel
  // -------------------------------------------------------------------------
  function montarTamanhos() {
    if (!produto.tamanhos.length) {
      elementos.blocoTamanhos?.classList.add('hidden');
      return;
    }
    elementos.blocoTamanhos?.classList.remove('hidden');
    elementos.tamanhos.innerHTML = '';

    produto.tamanhos.forEach((tamanho) => {
      const botao = document.createElement('button');
      botao.type = 'button';
      botao.dataset.tamanhoId = tamanho.id;
      botao.className = classeTamanho(tamanho.id === estado.tamanhoId);
      botao.innerHTML =
        `<span class="font-bold">${escapar(tamanho.tamanho)}</span>` +
        (tamanho.acrescimo_preco
          ? `<span class="ml-1 text-xs opacity-80">+${moeda(tamanho.acrescimo_preco)}</span>`
          : '');
      botao.addEventListener('click', () => {
        estado.tamanhoId = tamanho.id;
        montarTamanhos();
        aplicarNoViewer();
        atualizar();
      });
      elementos.tamanhos.appendChild(botao);
    });

    const atual = produto.tamanhos.find((t) => t.id === estado.tamanhoId);
    if (elementos.tamanhoDescricao) {
      elementos.tamanhoDescricao.textContent = atual?.descricao || '';
    }
  }

  function montarPartes() {
    elementos.partes.innerHTML = '';

    produto.partes.forEach((parte) => {
      const escolha = estado.partes.get(parte.id);
      const ativa = estado.parteAtiva === parte.id;

      const bloco = document.createElement('div');
      bloco.className =
        'rounded-fofo border bg-white p-4 shadow-fofo-suave transition ' +
        (ativa ? 'border-lilas-escuro ring-2 ring-lilas/30' : 'border-lavanda');

      // Cabeçalho da parte
      const cabecalho = document.createElement('div');
      cabecalho.className = 'flex items-start justify-between gap-3';

      const titulo = document.createElement('button');
      titulo.type = 'button';
      titulo.className = 'flex-1 text-left';
      titulo.innerHTML =
        `<span class="font-titulo text-base font-bold">${escapar(parte.nome)}</span>` +
        (parte.obrigatoria ? '' : '<span class="ml-2 text-xs text-texto-suave">(opcional)</span>') +
        (parte.descricao ? `<span class="block text-xs text-texto-suave">${escapar(parte.descricao)}</span>` : '');
      titulo.addEventListener('click', () => selecionarParte(parte.id));
      cabecalho.appendChild(titulo);

      if (parte.permite_remover) {
        const alternar = document.createElement('label');
        alternar.className = 'flex shrink-0 cursor-pointer items-center gap-2 text-xs text-texto-suave';
        alternar.innerHTML =
          `<input type="checkbox" ${escolha.incluido ? 'checked' : ''}
             class="h-4 w-4 rounded border-lavanda accent-lilas-escuro focus:ring-lilas/40"> incluir`;
        alternar.querySelector('input').addEventListener('change', (evento) => {
          escolha.incluido = evento.target.checked;
          montarPartes();
          aplicarNoViewer();
          atualizar();
        });
        cabecalho.appendChild(alternar);
      }

      bloco.appendChild(cabecalho);

      // Bolinhas de fio
      const paleta = document.createElement('div');
      paleta.className = 'mt-3 flex flex-wrap gap-2' + (escolha.incluido ? '' : ' opacity-40 pointer-events-none');

      parte.cores.forEach((cor) => {
        const selecionada = cor.id === escolha.corId;
        const bolinha = document.createElement('button');
        bolinha.type = 'button';
        bolinha.title = `${cor.nome} — ${cor.textura_label}` +
          (cor.custo_adicional ? ` (+${moeda(cor.custo_adicional)})` : '');
        bolinha.setAttribute('aria-label', bolinha.title);
        bolinha.setAttribute('aria-pressed', String(selecionada));
        bolinha.className =
          'relative h-10 w-10 rounded-full border-2 border-white shadow-fofo-suave transition hover:scale-110 active:scale-95 ' +
          (selecionada ? 'ring-2 ring-lilas-escuro ring-offset-2' : '');
        bolinha.style.background = cor.amostra ? `url(${cor.amostra}) center/cover` : cor.hex;
        if (cor.textura === 'metalizado' || cor.textura === 'brilho') {
          bolinha.style.backgroundImage =
            `linear-gradient(135deg, rgba(255,255,255,.75), transparent 55%), linear-gradient(${cor.hex}, ${cor.hex})`;
        }
        if (cor.custo_adicional) {
          const etiqueta = document.createElement('span');
          etiqueta.className =
            'absolute -bottom-1 -right-1 rounded-full bg-white px-1 text-[9px] font-bold text-lilas-escuro shadow';
          etiqueta.textContent = '+';
          bolinha.appendChild(etiqueta);
        }

        bolinha.addEventListener('click', () => {
          escolha.corId = cor.id;
          estado.parteAtiva = parte.id;
          montarPartes();
          aplicarNoViewer();
          destacar(parte.mesh);
          atualizar();
        });
        paleta.appendChild(bolinha);
      });

      bloco.appendChild(paleta);

      const corAtual = parte.cores.find((c) => c.id === escolha.corId);
      const legenda = document.createElement('p');
      legenda.className = 'mt-2 text-xs text-texto-suave';
      legenda.textContent = escolha.incluido
        ? corAtual
          ? `${corAtual.nome} · ${corAtual.textura_label}`
          : 'Escolha uma corzinha'
        : 'Esta parte não será feita.';
      bloco.appendChild(legenda);

      elementos.partes.appendChild(bloco);
    });
  }

  function selecionarParte(parteId) {
    estado.parteAtiva = estado.parteAtiva === parteId ? null : parteId;
    montarPartes();
    const parte = produto.partes.find((p) => p.id === estado.parteAtiva);
    destacar(parte ? parte.mesh : null);
  }

  // -------------------------------------------------------------------------
  // Cálculo local (prévia) — o servidor revalida antes de comprar
  // -------------------------------------------------------------------------
  function calcularLocalmente() {
    let preco = Number(produto.preco_base);
    let prazo = Number(produto.prazo_base_dias);
    const erros = [];

    const tamanho = produto.tamanhos.find((t) => t.id === estado.tamanhoId);
    if (produto.tamanhos.length && !tamanho) erros.push('Escolha um tamanho.');
    if (tamanho) {
      preco += Number(tamanho.acrescimo_preco);
      prazo += Number(tamanho.acrescimo_dias);
    }

    produto.partes.forEach((parte) => {
      const escolha = estado.partes.get(parte.id);
      if (!escolha.incluido) return;
      const cor = parte.cores.find((c) => c.id === escolha.corId);
      if (!cor) {
        if (parte.obrigatoria) erros.push(`Escolha uma cor para ${parte.nome}.`);
        return;
      }
      preco += Number(cor.custo_adicional);
      prazo += Number(cor.dias_adicionais);
    });

    if (estado.observacao && produto.permite_observacao) {
      preco += Number(produto.acrescimo_observacao);
      prazo += Number(produto.dias_observacao);
    }

    return { preco, prazo, erros };
  }

  function atualizar() {
    const { preco, prazo, erros } = calcularLocalmente();

    elementos.preco.textContent = moeda(preco);
    elementos.prazo.textContent = `${prazo} dias de produção`;
    elementos.config.value = JSON.stringify(configuracaoAtual());

    if (erros.length) {
      elementos.erros.classList.remove('hidden');
      elementos.erros.innerHTML = erros.map((e) => `<p>💔 ${escapar(e)}</p>`).join('');
      elementos.botaoAdicionar.disabled = true;
      elementos.botaoAdicionar.classList.add('opacity-50', 'cursor-not-allowed');
    } else {
      elementos.erros.classList.add('hidden');
      elementos.botaoAdicionar.disabled = false;
      elementos.botaoAdicionar.classList.remove('opacity-50', 'cursor-not-allowed');
    }

    revalidarNoServidor();
  }

  function configuracaoAtual() {
    return {
      tamanho_id: estado.tamanhoId,
      observacao: estado.observacao,
      partes: produto.partes.map((parte) => {
        const escolha = estado.partes.get(parte.id);
        return {
          parte_id: parte.id,
          cor_id: escolha.corId,
          incluido: escolha.incluido,
        };
      }),
    };
  }

  // Debounce: o servidor é a fonte da verdade, mas não precisa ser consultado
  // a cada clique numa bolinha.
  let temporizador = null;
  function revalidarNoServidor() {
    clearTimeout(temporizador);
    temporizador = setTimeout(async () => {
      try {
        const resposta = await fetch(form.dataset.urlCalcular, {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': csrf(),
            'X-Requested-With': 'XMLHttpRequest',
          },
          body: JSON.stringify({ configuracao: configuracaoAtual() }),
        });
        const dados = await resposta.json();
        if (dados.valido) {
          elementos.preco.textContent = dados.preco_formatado;
          elementos.prazo.textContent = dados.prazo_texto;
          elementos.erros.classList.add('hidden');
        } else if (dados.erros?.length) {
          elementos.erros.classList.remove('hidden');
          elementos.erros.innerHTML = dados.erros.map((e) => `<p>💔 ${escapar(e)}</p>`).join('');
        }
      } catch (erro) {
        // Sem rede: a prévia local continua valendo; o servidor revalida no POST.
        console.debug('[personalizacao] recálculo adiado:', erro);
      }
    }, 450);
  }

  // -------------------------------------------------------------------------
  // Integração com o visualizador 3D
  // -------------------------------------------------------------------------
  function aplicarNoViewer() {
    const viewer = window.VisualizadorCroche;
    if (!viewer) return;

    const tamanho = produto.tamanhos.find((t) => t.id === estado.tamanhoId);
    viewer.definirEscala(tamanho ? tamanho.escala : 1);

    produto.partes.forEach((parte) => {
      const escolha = estado.partes.get(parte.id);
      viewer.definirVisibilidade(parte.mesh, escolha.incluido);
      if (!escolha.incluido) return;
      const cor = parte.cores.find((c) => c.id === escolha.corId);
      if (cor) viewer.aplicarCor(parte.mesh, cor.hex, cor.rugosidade);
    });
  }

  function destacar(mesh) {
    window.VisualizadorCroche?.destacarParte(mesh);
  }

  document.addEventListener('viewer3d:pronto', () => {
    aplicarNoViewer();
  });

  document.addEventListener('viewer3d:indisponivel', () => {
    // Sem 3D o painel continua funcionando: o cliente escolhe pelas bolinhas.
    console.info('[personalizacao] visualizador indisponível — usando galeria 2D.');
  });

  // -------------------------------------------------------------------------
  // Ações
  // -------------------------------------------------------------------------
  elementos.observacao?.addEventListener('input', (evento) => {
    estado.observacao = evento.target.value.slice(0, produto.limite_observacao || 120);
    atualizar();
  });

  form.querySelector('[data-qtd-menos]')?.addEventListener('click', () => {
    elementos.quantidade.value = Math.max(1, Number(elementos.quantidade.value) - 1);
  });
  form.querySelector('[data-qtd-mais]')?.addEventListener('click', () => {
    elementos.quantidade.value = Math.min(20, Number(elementos.quantidade.value) + 1);
  });

  // Adicionar ao carrinho por fetch — sem recarregar a página.
  form.addEventListener('submit', async (evento) => {
    evento.preventDefault();
    elementos.botaoAdicionar.disabled = true;
    const textoOriginal = elementos.botaoAdicionar.textContent;
    elementos.botaoAdicionar.textContent = 'Separando os fios…';

    try {
      const resposta = await fetch(form.action, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-CSRFToken': csrf(),
          'X-Requested-With': 'XMLHttpRequest',
        },
        body: JSON.stringify({
          configuracao: configuracaoAtual(),
          quantidade: Number(elementos.quantidade?.value || 1),
        }),
      });
      const dados = await resposta.json();

      if (!resposta.ok || !dados.ok) {
        mostrarErros(dados.erros || ['Não conseguimos adicionar essa peça agora.']);
        return;
      }

      window.Croche?.atualizarBadgeCarrinho(dados.quantidade_carrinho);
      window.Croche?.confete();
      window.Croche?.aviso(dados.mensagem, 'sucesso');
    } catch (erro) {
      // Sem JS/rede o formulário ainda funciona no modo tradicional.
      form.submit();
      return;
    } finally {
      elementos.botaoAdicionar.disabled = false;
      elementos.botaoAdicionar.textContent = textoOriginal;
    }
  });

  // Salvar personalização
  form.querySelector('[data-salvar]')?.addEventListener('click', async () => {
    const nome = prompt('Dê um apelido para essa combinação (ex.: “Coelhinho da Alice”):', '');
    if (nome === null) return;
    await salvar(nome, false);
  });

  // Compartilhar
  form.querySelector('[data-compartilhar]')?.addEventListener('click', async () => {
    await salvar('', true);
  });

  async function salvar(nome, compartilhar) {
    try {
      const resposta = await fetch(form.dataset.urlSalvar, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-CSRFToken': csrf(),
          'X-Requested-With': 'XMLHttpRequest',
        },
        body: JSON.stringify({ configuracao: configuracaoAtual(), nome }),
      });
      const dados = await resposta.json();
      if (!dados.ok) {
        mostrarErros(dados.erros || ['Não conseguimos salvar agora.']);
        return;
      }

      if (compartilhar && navigator.share) {
        await navigator.share({
          title: produto.nome,
          text: 'Olha a peça que eu montei! 💜',
          url: dados.url,
        });
        return;
      }

      if (compartilhar && navigator.clipboard) {
        await navigator.clipboard.writeText(dados.url);
        mostrarAvisoSalvo('Link copiado! Cole onde quiser mostrar sua peça 💜');
        return;
      }

      mostrarAvisoSalvo(`${dados.mensagem} <a class="underline" href="${dados.url}">abrir link</a>`);
    } catch (erro) {
      mostrarErros(['Falha de conexão ao salvar.']);
    }
  }

  function mostrarAvisoSalvo(html) {
    if (!elementos.avisoSalvo) return;
    elementos.avisoSalvo.classList.remove('hidden');
    elementos.avisoSalvo.innerHTML = html;
  }

  function mostrarErros(erros) {
    elementos.erros.classList.remove('hidden');
    elementos.erros.innerHTML = erros.map((e) => `<p>💔 ${escapar(e)}</p>`).join('');
  }

  // -------------------------------------------------------------------------
  // Auxiliares
  // -------------------------------------------------------------------------
  function classeTamanho(ativo) {
    return (
      'rounded-full border px-5 py-2 text-sm transition active:scale-95 ' +
      (ativo
        ? 'border-lilas-escuro bg-lilas text-white shadow-fofo-suave'
        : 'border-lavanda bg-white hover:bg-card')
    );
  }

  function moeda(valor) {
    return Number(valor).toLocaleString('pt-BR', {
      style: 'currency',
      currency: 'BRL',
    });
  }

  function escapar(texto) {
    const div = document.createElement('div');
    div.textContent = texto ?? '';
    return div.innerHTML;
  }

  function csrf() {
    return form.querySelector('[name=csrfmiddlewaretoken]')?.value || '';
  }

  function lerJSON(id) {
    const elemento = document.getElementById(id);
    if (!elemento) return null;
    try {
      return JSON.parse(elemento.textContent);
    } catch (erro) {
      return null;
    }
  }

  // Arranque
  if (elementos.observacao && estado.observacao) {
    elementos.observacao.value = estado.observacao;
  }
  montarTamanhos();
  montarPartes();
  aplicarNoViewer();
  atualizar();
})();
