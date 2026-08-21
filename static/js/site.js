/**
 * site.js — comportamentos gerais do site (JavaScript puro).
 * Menus, busca com autocomplete, avisos flutuantes e as micro-interações fofas.
 */
(function () {
  'use strict';

  // --- Menus suspensos ------------------------------------------------------
  document.querySelectorAll('[data-menu]').forEach((menu) => {
    const botao = menu.querySelector('[data-menu-botao]');
    const painel = menu.querySelector('[data-menu-painel]');
    if (!botao || !painel) return;

    botao.addEventListener('click', (evento) => {
      evento.stopPropagation();
      document.querySelectorAll('[data-menu-painel]').forEach((outro) => {
        if (outro !== painel) outro.classList.add('hidden');
      });
      painel.classList.toggle('hidden');
    });
  });

  document.addEventListener('click', () => {
    document.querySelectorAll('[data-menu-painel]').forEach((painel) => painel.classList.add('hidden'));
  });

  document.addEventListener('keydown', (evento) => {
    if (evento.key === 'Escape') {
      document.querySelectorAll('[data-menu-painel]').forEach((p) => p.classList.add('hidden'));
    }
  });

  // --- Menu mobile ----------------------------------------------------------
  const botaoMobile = document.querySelector('[data-menu-mobile-botao]');
  const menuMobile = document.querySelector('[data-menu-mobile]');
  botaoMobile?.addEventListener('click', () => menuMobile?.classList.toggle('hidden'));

  // --- Filtros no mobile ----------------------------------------------------
  const botaoFiltros = document.querySelector('[data-filtros-botao]');
  const painelFiltros = document.querySelector('[data-filtros-painel]');
  botaoFiltros?.addEventListener('click', () => painelFiltros?.classList.toggle('hidden'));

  // --- Busca com autocomplete ----------------------------------------------
  const busca = document.querySelector('[data-busca]');
  if (busca) {
    const entrada = busca.querySelector('[data-busca-input]');
    const resultados = busca.querySelector('[data-busca-resultados]');
    let temporizador = null;

    entrada.addEventListener('input', () => {
      clearTimeout(temporizador);
      const termo = entrada.value.trim();
      if (termo.length < 2) {
        resultados.classList.add('hidden');
        return;
      }
      temporizador = setTimeout(async () => {
        try {
          const resposta = await fetch(`/busca/autocomplete/?q=${encodeURIComponent(termo)}`, {
            headers: { 'X-Requested-With': 'XMLHttpRequest' },
          });
          const dados = await resposta.json();
          if (!dados.resultados.length) {
            resultados.innerHTML =
              '<p class="px-4 py-3 text-sm text-texto-suave">Nada encontrado 🧶</p>';
          } else {
            resultados.innerHTML = dados.resultados
              .map(
                (item) => `
                <a href="${item.url}" class="flex items-center gap-3 px-4 py-2.5 text-sm transition hover:bg-card">
                  ${
                    item.imagem
                      ? `<img src="${item.imagem}" alt="" class="h-10 w-10 rounded-xl object-cover">`
                      : '<span class="grid h-10 w-10 place-items-center rounded-xl bg-card">🧶</span>'
                  }
                  <span class="flex-1">
                    <span class="block font-semibold">${item.nome}</span>
                    <span class="block text-xs text-texto-suave">${item.categoria}</span>
                  </span>
                  <span class="font-bold text-lilas-escuro">${item.preco}</span>
                </a>`
              )
              .join('');
          }
          resultados.classList.remove('hidden');
        } catch (erro) {
          resultados.classList.add('hidden');
        }
      }, 260);
    });

    document.addEventListener('click', (evento) => {
      if (!busca.contains(evento.target)) resultados.classList.add('hidden');
    });
  }

  // --- API pública ----------------------------------------------------------
  const Croche = {
    atualizarBadgeCarrinho(quantidade) {
      const badge = document.querySelector('[data-carrinho-badge]');
      if (!badge) return;
      badge.textContent = quantidade;
      badge.classList.toggle('hidden', !quantidade);
      badge.classList.remove('animate-pop');
      void badge.offsetWidth; // reinicia a animação
      badge.classList.add('animate-pop');
    },

    /** Aviso flutuante no canto — mesmo visual das mensagens do Django. */
    aviso(texto, tipo = 'info') {
      const cores = {
        sucesso: 'border-sucesso bg-sucesso/60',
        erro: 'border-alerta bg-alerta/60',
        info: 'border-lavanda bg-card',
      };
      const caixa = document.createElement('div');
      caixa.className =
        'animate-pop fixed bottom-5 right-5 z-50 max-w-xs rounded-fofo border px-5 py-3.5 text-sm shadow-fofo ' +
        (cores[tipo] || cores.info);
      caixa.setAttribute('role', 'status');
      caixa.textContent = texto;
      document.body.appendChild(caixa);
      setTimeout(() => {
        caixa.style.transition = 'opacity .4s, transform .4s';
        caixa.style.opacity = '0';
        caixa.style.transform = 'translateY(10px)';
        setTimeout(() => caixa.remove(), 400);
      }, 3200);
    },

    /** Coraçõezinhos ao adicionar no carrinho 💜 */
    confete() {
      const palco = document.getElementById('brindes-confete');
      if (!palco) return;
      const simbolos = ['💜', '🧶', '🎀', '✨', '🩷'];
      for (let i = 0; i < 18; i++) {
        const peca = document.createElement('span');
        peca.textContent = simbolos[i % simbolos.length];
        peca.className = 'confete';
        peca.style.left = `${Math.random() * 100}%`;
        peca.style.fontSize = `${14 + Math.random() * 16}px`;
        peca.style.animationDelay = `${Math.random() * 0.35}s`;
        peca.style.animationDuration = `${1.6 + Math.random() * 1.1}s`;
        palco.appendChild(peca);
        setTimeout(() => peca.remove(), 3000);
      }
    },

    csrf() {
      const campo = document.querySelector('[name=csrfmiddlewaretoken]');
      if (campo) return campo.value;
      const cookie = document.cookie.split('; ').find((c) => c.startsWith('csrftoken='));
      return cookie ? cookie.split('=')[1] : '';
    },
  };

  window.Croche = Croche;

  // --- Carrinho: quantidade e remoção sem recarregar ------------------------
  document.querySelectorAll('[data-item-carrinho]').forEach((linha) => {
    const id = linha.dataset.itemCarrinho;

    linha.querySelectorAll('[data-qtd-passo]').forEach((botao) => {
      botao.addEventListener('click', () => {
        const campo = linha.querySelector('[data-qtd-campo]');
        const novo = Math.max(0, Number(campo.value) + Number(botao.dataset.qtdPasso));
        campo.value = novo;
        enviarAtualizacao(linha, `/carrinho/item/${id}/atualizar/`, { quantidade: novo });
      });
    });

    linha.querySelector('[data-remover-item]')?.addEventListener('click', () => {
      enviarAtualizacao(linha, `/carrinho/item/${id}/remover/`, {}, true);
    });
  });

  async function enviarAtualizacao(linha, url, dados, remover) {
    const corpo = new URLSearchParams(dados);
    try {
      const resposta = await fetch(url, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/x-www-form-urlencoded',
          'X-CSRFToken': Croche.csrf(),
          'X-Requested-With': 'XMLHttpRequest',
        },
        body: corpo,
      });
      const resultado = await resposta.json();
      if (!resultado.ok) return;

      if (remover || dados.quantidade === 0) {
        linha.style.transition = 'opacity .3s, transform .3s';
        linha.style.opacity = '0';
        linha.style.transform = 'translateX(20px)';
        setTimeout(() => {
          linha.remove();
          if (resultado.vazio) window.location.reload();
        }, 300);
      } else {
        const item = resultado.itens.find((i) => String(i.id) === linha.dataset.itemCarrinho);
        if (item) linha.querySelector('[data-item-total]').textContent = item.total;
      }

      atualizarResumo(resultado);
      Croche.atualizarBadgeCarrinho(resultado.quantidade_carrinho);
    } catch (erro) {
      window.location.reload();
    }
  }

  function atualizarResumo(resultado) {
    const mapa = {
      '[data-resumo-subtotal]': resultado.subtotal,
      '[data-resumo-frete]': resultado.frete,
      '[data-resumo-desconto]': resultado.desconto,
      '[data-resumo-total]': resultado.total,
    };
    Object.entries(mapa).forEach(([seletor, valor]) => {
      const elemento = document.querySelector(seletor);
      if (elemento && valor !== undefined) elemento.textContent = valor;
    });
  }

  // --- Frete por CEP no checkout -------------------------------------------
  const botaoFrete = document.querySelector('[data-calcular-frete]');
  botaoFrete?.addEventListener('click', async () => {
    const campo = document.querySelector('[data-cep-frete]');
    const saida = document.querySelector('[data-resultado-frete]');
    if (!campo || !saida) return;

    saida.textContent = 'Calculando…';
    try {
      const resposta = await fetch(`/carrinho/frete/?cep=${encodeURIComponent(campo.value)}`);
      const dados = await resposta.json();
      saida.textContent = dados.ok
        ? `${dados.valor_formatado} · chega em até ${dados.prazo_dias} dias úteis após a produção`
        : dados.erro;
    } catch (erro) {
      saida.textContent = 'Não conseguimos calcular agora.';
    }
  });

  // --- Máscara simples de CEP ----------------------------------------------
  document.querySelectorAll('input[name$="cep"]').forEach((campo) => {
    campo.addEventListener('input', () => {
      const digitos = campo.value.replace(/\D/g, '').slice(0, 8);
      campo.value = digitos.length > 5 ? `${digitos.slice(0, 5)}-${digitos.slice(5)}` : digitos;
    });
  });
})();
