/**
 * viewer3d.js — visualizador 3D das peças de crochê.
 *
 * JavaScript puro + Three.js (sem bundler, sem framework).
 * Lê os dados da peça de `#produto-data` (injetado pelo Django com json_script)
 * e expõe `window.VisualizadorCroche` para o painel de personalização.
 *
 * Obrigatórios (CLAUDE.md §6): rotação por drag, zoom (scroll/pinça), botão de
 * resetar visão, iluminação suave, fundo lilás claro, troca de cor em tempo real,
 * destaque da parte selecionada e fallback 2D quando não houver WebGL.
 */

import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

const FUNDO = 0xf1e9fb;
const COR_DESTAQUE = new THREE.Color(0x9b6fd1);

/**
 * Trama de crochê desenhada em canvas, usada como relevo (bump) em todas as
 * partes. Os "V" são o ponto baixo visto de frente, em linhas alternadas.
 *
 * As UVs vêm do gerador em "tamanho de ponto", então a mesma textura dá a
 * densidade certa em qualquer peça, sem precisar ajustar repeat por mesh.
 */
function criarTexturaCroche() {
  const lado = 256;
  const pontos = 4; // 4×4 pontos por ladrilho — combina com o gerador de .glb
  const passo = lado / pontos;

  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = lado;
  const ctx = canvas.getContext('2d');

  ctx.fillStyle = '#6b6b6b'; // altura média: o "vão" entre os pontos
  ctx.fillRect(0, 0, lado, lado);
  ctx.lineCap = 'round';
  ctx.lineJoin = 'round';

  for (let linha = 0; linha < pontos; linha++) {
    const y = linha * passo;
    const deslocamento = linha % 2 ? passo / 2 : 0;

    for (let coluna = -1; coluna <= pontos; coluna++) {
      const x = coluna * passo + deslocamento;

      // Sombra do ponto de baixo, para dar profundidade à trama.
      ctx.strokeStyle = 'rgba(30, 30, 30, 0.55)';
      ctx.lineWidth = passo * 0.4;
      ctx.beginPath();
      ctx.moveTo(x + passo * 0.14, y + passo * 0.24);
      ctx.lineTo(x + passo * 0.5, y + passo * 0.9);
      ctx.lineTo(x + passo * 0.86, y + passo * 0.24);
      ctx.stroke();

      // O fio em si, mais alto no topo da laçada.
      const relevo = ctx.createLinearGradient(x, y, x, y + passo);
      relevo.addColorStop(0, '#f6f6f6');
      relevo.addColorStop(0.7, '#c8c8c8');
      relevo.addColorStop(1, '#8f8f8f');
      ctx.strokeStyle = relevo;
      ctx.lineWidth = passo * 0.3;
      ctx.beginPath();
      ctx.moveTo(x + passo * 0.14, y + passo * 0.18);
      ctx.lineTo(x + passo * 0.5, y + passo * 0.82);
      ctx.lineTo(x + passo * 0.86, y + passo * 0.18);
      ctx.stroke();
    }
  }

  const textura = new THREE.CanvasTexture(canvas);
  textura.wrapS = textura.wrapT = THREE.RepeatWrapping;
  textura.anisotropy = 8;
  textura.colorSpace = THREE.NoColorSpace; // mapa de relevo, não de cor
  return textura;
}

const TEXTURA_CROCHE = criarTexturaCroche();

const container = document.querySelector('[data-viewer]');
if (container) iniciar(container);

function iniciar(container) {
  const elementoCarregando = container.querySelector('[data-viewer-carregando]');
  const elementoFallback = container.querySelector('[data-viewer-fallback]');
  const elementoProgresso = container.querySelector('[data-viewer-progresso]');
  const urlModelo = container.dataset.modelo;

  if (!temSuporteWebGL() || !urlModelo) {
    mostrarFallback(elementoCarregando, elementoFallback, !urlModelo);
    return;
  }

  // --- Cena ---------------------------------------------------------------
  const cena = new THREE.Scene();
  cena.background = new THREE.Color(FUNDO);

  const camera = new THREE.PerspectiveCamera(38, 1, 0.1, 200);
  camera.position.set(0, 0.6, 4);

  let renderizador;
  try {
    renderizador = new THREE.WebGLRenderer({ antialias: true, alpha: false });
  } catch (erro) {
    console.warn('[viewer3d] WebGL indisponível:', erro);
    mostrarFallback(elementoCarregando, elementoFallback, false);
    return;
  }

  renderizador.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  renderizador.outputColorSpace = THREE.SRGBColorSpace;
  renderizador.toneMapping = THREE.ACESFilmicToneMapping;
  renderizador.toneMappingExposure = 1.05;
  renderizador.shadowMap.enabled = true;
  renderizador.shadowMap.type = THREE.PCFSoftShadowMap;
  renderizador.domElement.classList.add('viewer3d-canvas');
  renderizador.domElement.setAttribute('aria-label', 'Visualização 3D da peça');
  container.appendChild(renderizador.domElement);

  // --- Iluminação de estúdio suave ---------------------------------------
  cena.add(new THREE.HemisphereLight(0xffffff, 0xe6d9f5, 1.15));
  cena.add(new THREE.AmbientLight(0xffffff, 0.35));

  const luzPrincipal = new THREE.DirectionalLight(0xffffff, 1.5);
  luzPrincipal.position.set(3, 5, 4);
  luzPrincipal.castShadow = true;
  luzPrincipal.shadow.mapSize.set(1024, 1024);
  luzPrincipal.shadow.radius = 4;
  cena.add(luzPrincipal);

  const luzPreenchimento = new THREE.DirectionalLight(0xf7c9de, 0.5);
  luzPreenchimento.position.set(-4, 2, -3);
  cena.add(luzPreenchimento);

  // Chão discreto só para receber a sombrinha.
  const chao = new THREE.Mesh(
    new THREE.CircleGeometry(6, 48),
    new THREE.ShadowMaterial({ opacity: 0.16 })
  );
  chao.rotation.x = -Math.PI / 2;
  chao.receiveShadow = true;
  cena.add(chao);

  // --- Controles ----------------------------------------------------------
  const controles = new OrbitControls(camera, renderizador.domElement);
  controles.enableDamping = true;
  controles.dampingFactor = 0.08;
  controles.enablePan = true;
  controles.panSpeed = 0.5;
  controles.rotateSpeed = 0.9;
  controles.zoomSpeed = 0.8;
  controles.minDistance = 1;
  controles.maxDistance = 12;
  controles.maxPolarAngle = Math.PI * 0.92;
  controles.autoRotateSpeed = 1.8;
  controles.touches = {
    ONE: THREE.TOUCH.ROTATE,
    TWO: THREE.TOUCH.DOLLY_PAN, // pinça = zoom
  };

  // --- Estado do modelo ---------------------------------------------------
  const grupo = new THREE.Group();
  cena.add(grupo);

  /** mesh id (cadastro do admin) → array de meshes do .glb */
  const partesPorId = new Map();
  let modelo = null;
  let parteDestacada = null;
  let posicaoInicialCamera = camera.position.clone();
  let alvoInicial = new THREE.Vector3();

  // --- Carregamento -------------------------------------------------------
  new GLTFLoader().load(
    urlModelo,
    (gltf) => {
      modelo = gltf.scene;
      modelo.traverse((no) => {
        if (!no.isMesh) return;
        no.castShadow = true;
        no.receiveShadow = true;
        // Material próprio por mesh — permite trocar a cor de uma parte só.
        no.material = no.material.clone();
        aplicarAcabamentoCroche(no.material);
        registrarParte(no);
      });

      grupo.add(modelo);
      enquadrar();
      esconder(elementoCarregando);
      container.dispatchEvent(
        new CustomEvent('viewer3d:pronto', { bubbles: true, detail: api })
      );
      document.dispatchEvent(new CustomEvent('viewer3d:pronto', { detail: api }));
    },
    (evento) => {
      if (elementoProgresso && evento.total) {
        const pct = Math.round((evento.loaded / evento.total) * 100);
        elementoProgresso.textContent = `${pct}%`;
      }
    },
    (erro) => {
      console.error('[viewer3d] Falha ao carregar o modelo:', erro);
      mostrarFallback(elementoCarregando, elementoFallback, false);
    }
  );

  /**
   * Deixa o material com cara de fio: opaco, fosco e com a trama em relevo.
   * As peças precisam parecer sólidas — nada de transparência.
   */
  function aplicarAcabamentoCroche(material) {
    material.side = THREE.FrontSide;
    material.transparent = false;
    material.opacity = 1;
    material.depthWrite = true;
    material.depthTest = true;
    material.alphaTest = 0;
    material.flatShading = false;

    if ('roughness' in material) material.roughness = 0.95;
    if ('metalness' in material) material.metalness = 0.0;

    material.bumpMap = TEXTURA_CROCHE;
    material.bumpScale = 0.6;
    material.needsUpdate = true;
  }

  function registrarParte(mesh) {
    const chaves = new Set();
    if (mesh.name) chaves.add(normalizar(mesh.name));
    if (mesh.material?.name) chaves.add(normalizar(mesh.material.name));
    if (mesh.parent?.name) chaves.add(normalizar(mesh.parent.name));
    chaves.forEach((chave) => {
      if (!partesPorId.has(chave)) partesPorId.set(chave, []);
      partesPorId.get(chave).push(mesh);
    });
  }

  function meshesDaParte(meshId) {
    return partesPorId.get(normalizar(meshId)) || [];
  }

  function enquadrar() {
    if (!modelo) return;
    const caixa = new THREE.Box3().setFromObject(modelo);
    const tamanho = caixa.getSize(new THREE.Vector3());
    const centro = caixa.getCenter(new THREE.Vector3());

    // Centraliza a peça na origem e apoia no "chão".
    modelo.position.sub(centro);
    modelo.position.y += tamanho.y / 2;
    chao.position.y = 0;

    const maior = Math.max(tamanho.x, tamanho.y, tamanho.z) || 1;
    const distancia = ((maior / 2) / Math.tan((camera.fov * Math.PI) / 360)) * 1.5;

    // Vista de três quartos, sempre com a mesma inclinação: definir a câmera por
    // ângulos (e não por deslocamentos) garante que uma peça achatada como o
    // tapete apareça de cima, e não vista de perfil.
    const elevacao = THREE.MathUtils.degToRad(24);
    const azimute = THREE.MathUtils.degToRad(22);

    alvoInicial = new THREE.Vector3(0, tamanho.y / 2, 0);
    posicaoInicialCamera = new THREE.Vector3(
      Math.sin(azimute) * Math.cos(elevacao),
      Math.sin(elevacao),
      Math.cos(azimute) * Math.cos(elevacao)
    )
      .multiplyScalar(distancia)
      .add(alvoInicial);

    controles.minDistance = maior * 0.6;
    controles.maxDistance = maior * 6;
    camera.near = maior / 100;
    camera.far = maior * 60;
    camera.updateProjectionMatrix();
    resetarVisao();
  }

  function resetarVisao() {
    camera.position.copy(posicaoInicialCamera);
    controles.target.copy(alvoInicial);
    controles.update();
  }

  // --- API pública para o painel de personalização ------------------------
  const api = {
    pronto: true,

    /** Troca a cor de uma parte em tempo real, mantendo o acabamento de fio. */
    aplicarCor(meshId, hex, rugosidade = 0.9) {
      const cor = new THREE.Color(hex);
      meshesDaParte(meshId).forEach((mesh) => {
        const material = mesh.material;
        if (!material.color) return;

        material.color.copy(cor);
        if ('roughness' in material) material.roughness = rugosidade;
        if ('metalness' in material) {
          material.metalness = rugosidade < 0.35 ? 0.55 : 0.0;
        }

        // Fio pelúcia embaça a trama; fio metalizado a deixa mais marcada.
        material.bumpScale =
          rugosidade >= 0.98 ? 0.3 : rugosidade < 0.35 ? 0.75 : 0.6;

        material.needsUpdate = true;
      });
    },

    /** Mostra/esconde uma parte opcional (ex.: laço removível). */
    definirVisibilidade(meshId, visivel) {
      meshesDaParte(meshId).forEach((mesh) => {
        mesh.visible = !!visivel;
      });
    },

    /** Destaca a parte que o cliente está editando no painel. */
    destacarParte(meshId) {
      limparDestaque();
      if (!meshId) return;
      const meshes = meshesDaParte(meshId);
      if (!meshes.length) return;
      parteDestacada = meshes;
      meshes.forEach((mesh) => {
        if (!mesh.material.emissive) return;
        mesh.userData.emissiveOriginal = mesh.material.emissive.clone();
        mesh.userData.intensidadeOriginal = mesh.material.emissiveIntensity ?? 1;
        // Suave o bastante para a cor escolhida continuar legível sob o destaque.
        mesh.material.emissive.copy(COR_DESTAQUE);
        mesh.material.emissiveIntensity = 0.3;
      });
    },

    limparDestaque,

    /** Aplica o fator de escala da variação de tamanho. */
    definirEscala(fator = 1) {
      grupo.scale.setScalar(Number(fator) || 1);
    },

    resetarVisao,

    alternarGiroAutomatico() {
      controles.autoRotate = !controles.autoRotate;
      return controles.autoRotate;
    },

    /** Aplica de uma vez uma configuração inteira (usado ao abrir a página). */
    aplicarConfiguracao(estado) {
      if (!estado) return;
      if (estado.escala) api.definirEscala(estado.escala);
      (estado.partes || []).forEach((parte) => {
        api.definirVisibilidade(parte.mesh, parte.incluido !== false);
        if (parte.incluido !== false && parte.hex) {
          api.aplicarCor(parte.mesh, parte.hex, parte.rugosidade);
        }
      });
    },

    /** PNG da visualização atual — usado no compartilhamento. */
    capturarImagem() {
      renderizador.render(cena, camera);
      return renderizador.domElement.toDataURL('image/png');
    },

    partesDisponiveis() {
      return Array.from(partesPorId.keys());
    },
  };

  function limparDestaque() {
    if (!parteDestacada) return;
    parteDestacada.forEach((mesh) => {
      if (!mesh.material.emissive || !mesh.userData.emissiveOriginal) return;
      mesh.material.emissive.copy(mesh.userData.emissiveOriginal);
      mesh.material.emissiveIntensity = mesh.userData.intensidadeOriginal;
    });
    parteDestacada = null;
  }

  window.VisualizadorCroche = api;

  // --- Botões de controle -------------------------------------------------
  container.querySelector('[data-viewer-reset]')?.addEventListener('click', resetarVisao);

  const botaoGirar = container.querySelector('[data-viewer-girar]');
  botaoGirar?.addEventListener('click', () => {
    const girando = api.alternarGiroAutomatico();
    botaoGirar.textContent = girando ? '❚❚' : '▶';
    botaoGirar.title = girando ? 'Parar de girar' : 'Girar sozinho';
  });

  // --- Loop e responsividade ---------------------------------------------
  function redimensionar() {
    const largura = container.clientWidth;
    const altura = container.clientHeight || largura;
    renderizador.setSize(largura, altura, false);
    camera.aspect = largura / altura;
    camera.updateProjectionMatrix();
  }

  new ResizeObserver(redimensionar).observe(container);
  redimensionar();

  let visivelNaTela = true;
  new IntersectionObserver(
    ([entrada]) => {
      visivelNaTela = entrada.isIntersecting;
    },
    { threshold: 0.01 }
  ).observe(container);

  renderizador.setAnimationLoop(() => {
    if (!visivelNaTela) return; // economiza bateria no celular
    controles.update();
    renderizador.render(cena, camera);
  });
}

// ---------------------------------------------------------------------------
// Auxiliares
// ---------------------------------------------------------------------------
function temSuporteWebGL() {
  try {
    const canvas = document.createElement('canvas');
    return !!(
      window.WebGLRenderingContext &&
      (canvas.getContext('webgl2') || canvas.getContext('webgl'))
    );
  } catch (erro) {
    return false;
  }
}

function mostrarFallback(elementoCarregando, elementoFallback, semModelo) {
  esconder(elementoCarregando);
  if (!elementoFallback) return;
  elementoFallback.classList.remove('hidden');
  if (semModelo) {
    const aviso = elementoFallback.querySelector('p');
    if (aviso) aviso.textContent = 'Esta peça ainda não tem modelo 3D — veja as fotos 💜';
  }
  document.dispatchEvent(new CustomEvent('viewer3d:indisponivel'));
}

function esconder(elemento) {
  elemento?.classList.add('hidden');
}

function normalizar(texto) {
  return String(texto || '')
    .trim()
    .toLowerCase()
    .normalize('NFD')
    .replace(/[̀-ͯ]/g, '');
}
