"""
Gerador de modelos `.glb` simples, sem dependências externas.

Serve para criar as peças de demonstração do catálogo: cada parte vira um mesh
com **nome próprio** dentro do arquivo, que é exatamente o que o admin cadastra
em `ParteProduto.mesh_id_no_modelo` e o que o `viewer3d.js` procura para trocar
a cor em tempo real.

Não é um modelador 3D — é o mínimo para o fluxo funcionar de ponta a ponta com
peças reconhecíveis (esferas, caixas, toros, cilindros e cones).

Duas garantias importantes para as peças aparecerem **sólidas**:

1. Toda primitiva recebe coordenadas de textura (UV) em "tamanho de ponto", para
   o visualizador aplicar a trama de crochê com a mesma densidade em qualquer
   parte, sem emenda aparente ao dar a volta na peça.
2. Antes de gravar, a orientação de cada triângulo é conferida contra a normal
   dos vértices e corrigida se estiver invertida — winding invertido faz o
   backface culling comer a face da frente e a peça parecer transparente.
"""

from __future__ import annotations

import json
import math
import struct

Vetor = tuple[float, float, float]

#: Lado, em unidades do modelo, que corresponde a um ladrilho da textura de
#: crochê (a textura tem 4×4 pontos). Menor = pontinhos menores e mais juntos.
TAMANHO_LADRILHO = 0.45


# ---------------------------------------------------------------------------
# Primitivas geométricas — todas devolvem (posições, normais, uvs, índices)
# ---------------------------------------------------------------------------
def esfera(centro: Vetor = (0, 0, 0), raios: Vetor = (1, 1, 1), segmentos=32, aneis=24):
    """Esfera/elipsoide com o centro e os raios já aplicados nos vértices."""
    posicoes, normais, uvs, indices = [], [], [], []
    cx, cy, cz = centro
    rx, ry, rz = raios

    ladrilhos_u = _ladrilhos(2 * math.pi * (rx + rz) / 2)
    ladrilhos_v = (math.pi * ry) / TAMANHO_LADRILHO

    for i in range(aneis + 1):
        theta = math.pi * i / aneis
        sin_t, cos_t = math.sin(theta), math.cos(theta)
        for j in range(segmentos + 1):
            phi = 2 * math.pi * j / segmentos
            nx, ny, nz = sin_t * math.cos(phi), cos_t, sin_t * math.sin(phi)
            posicoes.append((cx + nx * rx, cy + ny * ry, cz + nz * rz))
            normais.append(_normalizar((nx / rx, ny / ry, nz / rz)))
            uvs.append((ladrilhos_u * j / segmentos, ladrilhos_v * i / aneis))

    for i in range(aneis):
        for j in range(segmentos):
            a = i * (segmentos + 1) + j
            b = a + segmentos + 1
            indices += [a, b, a + 1, b, b + 1, a + 1]

    return posicoes, normais, uvs, indices


def caixa(centro: Vetor = (0, 0, 0), tamanho: Vetor = (1, 1, 1)):
    """Caixa com normais por face (arestas bem definidas)."""
    cx, cy, cz = centro
    hx, hy, hz = tamanho[0] / 2, tamanho[1] / 2, tamanho[2] / 2

    faces = [
        ((0, 0, 1), [(-hx, -hy, hz), (hx, -hy, hz), (hx, hy, hz), (-hx, hy, hz)]),
        ((0, 0, -1), [(hx, -hy, -hz), (-hx, -hy, -hz), (-hx, hy, -hz), (hx, hy, -hz)]),
        ((1, 0, 0), [(hx, -hy, hz), (hx, -hy, -hz), (hx, hy, -hz), (hx, hy, hz)]),
        ((-1, 0, 0), [(-hx, -hy, -hz), (-hx, -hy, hz), (-hx, hy, hz), (-hx, hy, -hz)]),
        ((0, 1, 0), [(-hx, hy, hz), (hx, hy, hz), (hx, hy, -hz), (-hx, hy, -hz)]),
        ((0, -1, 0), [(-hx, -hy, -hz), (hx, -hy, -hz), (hx, -hy, hz), (-hx, -hy, hz)]),
    ]

    posicoes, normais, uvs, indices = [], [], [], []
    for normal, cantos in faces:
        base = len(posicoes)
        largura = _distancia(cantos[0], cantos[1]) / TAMANHO_LADRILHO
        altura = _distancia(cantos[1], cantos[2]) / TAMANHO_LADRILHO
        for canto, uv in zip(
            cantos, [(0, 0), (largura, 0), (largura, altura), (0, altura)]
        ):
            posicoes.append((cx + canto[0], cy + canto[1], cz + canto[2]))
            normais.append(normal)
            uvs.append(uv)
        indices += [base, base + 1, base + 2, base, base + 2, base + 3]

    return posicoes, normais, uvs, indices


def toro(centro: Vetor = (0, 0, 0), raio=1.0, tubo=0.2, segmentos=32, aneis=28, plano="xy"):
    """Toro — usado para alças de bolsa, argolas e bordas de tapete."""
    posicoes, normais, uvs, indices = [], [], [], []
    cx, cy, cz = centro

    ladrilhos_u = _ladrilhos(2 * math.pi * raio)
    ladrilhos_v = _ladrilhos(2 * math.pi * tubo)

    for i in range(aneis + 1):
        u = 2 * math.pi * i / aneis
        for j in range(segmentos + 1):
            v = 2 * math.pi * j / segmentos
            eixo = raio + tubo * math.cos(v)
            px, py, pz = eixo * math.cos(u), eixo * math.sin(u), tubo * math.sin(v)
            nx, ny, nz = math.cos(v) * math.cos(u), math.cos(v) * math.sin(u), math.sin(v)

            if plano == "xz":  # deitado (tapete)
                px, py, pz = px, pz, py
                nx, ny, nz = nx, nz, ny

            posicoes.append((cx + px, cy + py, cz + pz))
            normais.append(_normalizar((nx, ny, nz)))
            uvs.append((ladrilhos_u * i / aneis, ladrilhos_v * j / segmentos))

    for i in range(aneis):
        for j in range(segmentos):
            a = i * (segmentos + 1) + j
            b = a + segmentos + 1
            indices += [a, b, a + 1, b, b + 1, a + 1]

    return posicoes, normais, uvs, indices


def cilindro(centro: Vetor = (0, 0, 0), raio=1.0, altura=0.2, segmentos=40, tampas=True):
    """Cilindro — base de tapetes, cestos e potinhos."""
    posicoes, normais, uvs, indices = [], [], [], []
    cx, cy, cz = centro
    meia = altura / 2

    ladrilhos_u = _ladrilhos(2 * math.pi * raio)
    ladrilhos_v = altura / TAMANHO_LADRILHO

    # Lateral
    for j in range(segmentos + 1):
        angulo = 2 * math.pi * j / segmentos
        nx, nz = math.cos(angulo), math.sin(angulo)
        u = ladrilhos_u * j / segmentos
        posicoes += [
            (cx + nx * raio, cy - meia, cz + nz * raio),
            (cx + nx * raio, cy + meia, cz + nz * raio),
        ]
        normais += [(nx, 0, nz), (nx, 0, nz)]
        uvs += [(u, 0.0), (u, ladrilhos_v)]

    for j in range(segmentos):
        a = j * 2
        indices += [a, a + 2, a + 1, a + 1, a + 2, a + 3]

    if not tampas:
        return posicoes, normais, uvs, indices

    for sinal, normal in ((1, (0, 1, 0)), (-1, (0, -1, 0))):
        centro_idx = len(posicoes)
        posicoes.append((cx, cy + sinal * meia, cz))
        normais.append(normal)
        uvs.append((0.0, 0.0))
        inicio = len(posicoes)
        for j in range(segmentos + 1):
            angulo = 2 * math.pi * j / segmentos
            px, pz = math.cos(angulo) * raio, math.sin(angulo) * raio
            posicoes.append((cx + px, cy + sinal * meia, cz + pz))
            normais.append(normal)
            uvs.append((px / TAMANHO_LADRILHO, pz / TAMANHO_LADRILHO))
        for j in range(segmentos):
            indices += [centro_idx, inicio + j, inicio + j + 1]

    return posicoes, normais, uvs, indices


def cone(base: Vetor = (0, 0, 0), raios=1.0, altura=1.0, segmentos=40, invertido=False):
    """
    Cone (ou cone elíptico) com a base em `base`.

    `raios` aceita um número ou o par `(rx, rz)` — a base elíptica é o que
    permite encaixar a ponta do coração entre os lóbulos sem a tampa da base
    escapar para fora da peça.
    """
    posicoes, normais, uvs, indices = [], [], [], []
    bx, by, bz = base
    rx, rz = (raios, raios) if isinstance(raios, (int, float)) else raios
    sinal = -1 if invertido else 1

    ladrilhos_u = _ladrilhos(2 * math.pi * (rx + rz) / 2)
    ladrilhos_v = math.sqrt(((rx + rz) / 2) ** 2 + altura**2) / TAMANHO_LADRILHO

    for j in range(segmentos + 1):
        angulo = 2 * math.pi * j / segmentos
        cos_a, sin_a = math.cos(angulo), math.sin(angulo)
        u = ladrilhos_u * j / segmentos
        normal = _normalizar(
            (altura * rz * cos_a, sinal * rx * rz, altura * rx * sin_a)
        )

        # Vértice da base e o ápice correspondente (duplicado por segmento).
        posicoes.append((bx + cos_a * rx, by, bz + sin_a * rz))
        normais.append(normal)
        uvs.append((u, ladrilhos_v))

        posicoes.append((bx, by + sinal * altura, bz))
        normais.append(normal)
        uvs.append((u, 0.0))

    for j in range(segmentos):
        a = j * 2
        indices += [a, a + 2, a + 1]

    # Tampa da base
    centro_idx = len(posicoes)
    posicoes.append((bx, by, bz))
    normais.append((0, -sinal, 0))
    uvs.append((0.0, 0.0))
    inicio = len(posicoes)
    for j in range(segmentos + 1):
        angulo = 2 * math.pi * j / segmentos
        px, pz = math.cos(angulo) * rx, math.sin(angulo) * rz
        posicoes.append((bx + px, by, bz + pz))
        normais.append((0, -sinal, 0))
        uvs.append((px / TAMANHO_LADRILHO, pz / TAMANHO_LADRILHO))
    for j in range(segmentos):
        indices += [centro_idx, inicio + j, inicio + j + 1]

    return posicoes, normais, uvs, indices


def _ladrilhos(comprimento: float) -> float:
    """
    Quantos ladrilhos de textura cabem numa volta fechada.

    Arredondar para inteiro é o que faz a trama fechar sem emenda visível
    quando a superfície dá a volta em si mesma.
    """
    return max(1.0, round(comprimento / TAMANHO_LADRILHO))


def _normalizar(vetor: Vetor) -> Vetor:
    x, y, z = vetor
    tamanho = math.sqrt(x * x + y * y + z * z) or 1.0
    return (x / tamanho, y / tamanho, z / tamanho)


def _distancia(a: Vetor, b: Vetor) -> float:
    return math.sqrt(sum((a[i] - b[i]) ** 2 for i in range(3)))


def _corrigir_orientacao(posicoes, normais, indices) -> list[int]:
    """
    Garante que todo triângulo aponte para fora.

    Compara a normal geométrica (produto vetorial das arestas) com a média das
    normais dos vértices e inverte o triângulo quando elas discordam. Sem isso,
    uma primitiva com o winding trocado some sob o backface culling e a peça
    parece transparente — dá para ver o interior dela.
    """
    corrigidos = list(indices)
    for t in range(0, len(corrigidos), 3):
        i0, i1, i2 = corrigidos[t], corrigidos[t + 1], corrigidos[t + 2]
        p0, p1, p2 = posicoes[i0], posicoes[i1], posicoes[i2]

        aresta1 = tuple(p1[k] - p0[k] for k in range(3))
        aresta2 = tuple(p2[k] - p0[k] for k in range(3))
        geometrica = (
            aresta1[1] * aresta2[2] - aresta1[2] * aresta2[1],
            aresta1[2] * aresta2[0] - aresta1[0] * aresta2[2],
            aresta1[0] * aresta2[1] - aresta1[1] * aresta2[0],
        )
        media = tuple(
            (normais[i0][k] + normais[i1][k] + normais[i2][k]) / 3 for k in range(3)
        )
        if sum(geometrica[k] * media[k] for k in range(3)) < 0:
            corrigidos[t + 1], corrigidos[t + 2] = i2, i1

    return corrigidos


# ---------------------------------------------------------------------------
# Montagem do arquivo .glb
# ---------------------------------------------------------------------------
def gerar_glb(partes: dict[str, dict]) -> bytes:
    """
    Monta um `.glb` binário a partir de um dicionário de partes.

        partes = {
            "corpo": {"cor": "#C9A7EB", "primitivas": [esfera(...), esfera(...)]},
            "laco":  {"cor": "#F7C9DE", "primitivas": [toro(...)]},
        }

    O **nome de cada chave vira o nome do node, do mesh e do material** no
    arquivo — é por ele que o visualizador encontra a parte para trocar a cor.
    """
    binario = bytearray()
    acessores, views, meshes, materiais, nodes = [], [], [], [], []

    for indice_parte, (nome, dados) in enumerate(partes.items()):
        materiais.append(
            {
                "name": nome,
                "pbrMetallicRoughness": {
                    "baseColorFactor": [*_hex_para_rgb(dados.get("cor", "#C9A7EB")), 1.0],
                    "metallicFactor": 0.0,
                    "roughnessFactor": 0.95,
                },
                "alphaMode": "OPAQUE",
                "doubleSided": False,
            }
        )

        primitivas = []
        for posicoes, normais, uvs, indices in dados["primitivas"]:
            indices = _corrigir_orientacao(posicoes, normais, indices)

            idx_pos = _adicionar_acessor(
                binario, views, acessores,
                dados=_empacotar(posicoes, 3), tipo="VEC3",
                componente=5126, contagem=len(posicoes), alvo=34962,
                minimo=[min(p[i] for p in posicoes) for i in range(3)],
                maximo=[max(p[i] for p in posicoes) for i in range(3)],
            )
            idx_norm = _adicionar_acessor(
                binario, views, acessores,
                dados=_empacotar(normais, 3), tipo="VEC3",
                componente=5126, contagem=len(normais), alvo=34962,
            )
            idx_uv = _adicionar_acessor(
                binario, views, acessores,
                dados=_empacotar(uvs, 2), tipo="VEC2",
                componente=5126, contagem=len(uvs), alvo=34962,
            )
            idx_ind = _adicionar_acessor(
                binario, views, acessores,
                dados=struct.pack(f"<{len(indices)}H", *indices), tipo="SCALAR",
                componente=5123, contagem=len(indices), alvo=34963,
            )
            primitivas.append(
                {
                    "attributes": {
                        "POSITION": idx_pos,
                        "NORMAL": idx_norm,
                        "TEXCOORD_0": idx_uv,
                    },
                    "indices": idx_ind,
                    "material": indice_parte,
                    "mode": 4,
                }
            )

        meshes.append({"name": nome, "primitives": primitivas})
        nodes.append({"name": nome, "mesh": indice_parte})

    gltf = {
        "asset": {"version": "2.0", "generator": "Vity Linhas — gerador de demonstração"},
        "scene": 0,
        "scenes": [{"nodes": list(range(len(nodes)))}],
        "nodes": nodes,
        "meshes": meshes,
        "materials": materiais,
        "accessors": acessores,
        "bufferViews": views,
        "buffers": [{"byteLength": len(binario)}],
    }

    return _empacotar_glb(gltf, bytes(binario))


def _adicionar_acessor(binario, views, acessores, *, dados, tipo, componente,
                       contagem, alvo, minimo=None, maximo=None) -> int:
    while len(binario) % 4:
        binario.append(0)

    views.append(
        {"buffer": 0, "byteOffset": len(binario), "byteLength": len(dados), "target": alvo}
    )
    binario.extend(dados)

    acessor = {
        "bufferView": len(views) - 1,
        "componentType": componente,
        "count": contagem,
        "type": tipo,
    }
    if minimo is not None:
        acessor["min"] = minimo
        acessor["max"] = maximo
    acessores.append(acessor)
    return len(acessores) - 1


def _empacotar(valores, componentes: int) -> bytes:
    plano = [c for v in valores for c in v[:componentes]]
    return struct.pack(f"<{len(plano)}f", *plano)


def _empacotar_glb(gltf: dict, binario: bytes) -> bytes:
    json_bytes = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    json_bytes += b" " * ((4 - len(json_bytes) % 4) % 4)
    binario += b"\x00" * ((4 - len(binario) % 4) % 4)

    total = 12 + 8 + len(json_bytes) + 8 + len(binario)
    saida = bytearray()
    saida += struct.pack("<III", 0x46546C67, 2, total)          # cabeçalho glTF
    saida += struct.pack("<II", len(json_bytes), 0x4E4F534A)    # chunk JSON
    saida += json_bytes
    saida += struct.pack("<II", len(binario), 0x004E4942)       # chunk BIN
    saida += binario
    return bytes(saida)


def _hex_para_rgb(valor: str) -> list[float]:
    """#RRGGBB → [r, g, b] linear (glTF usa espaço linear no baseColorFactor)."""
    valor = valor.lstrip("#")
    canais = [int(valor[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [
        c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in canais
    ]


# ---------------------------------------------------------------------------
# Peças de demonstração
# ---------------------------------------------------------------------------
def coelho_amigurumi() -> bytes:
    """Coelhinho: corpo, cabeça, orelhas, focinho, patas e laço."""
    return gerar_glb(
        {
            "corpo": {"cor": "#C9A7EB", "primitivas": [esfera((0, 0.95, 0), (0.92, 1.05, 0.92))]},
            "cabeca": {"cor": "#C9A7EB", "primitivas": [esfera((0, 2.45, 0), (0.78, 0.74, 0.78))]},
            "orelhas": {
                "cor": "#E6D9F5",
                "primitivas": [
                    esfera((-0.33, 3.35, -0.05), (0.17, 0.62, 0.12)),
                    esfera((0.33, 3.35, -0.05), (0.17, 0.62, 0.12)),
                ],
            },
            "focinho": {"cor": "#F7C9DE", "primitivas": [esfera((0, 2.32, 0.68), (0.26, 0.2, 0.2))]},
            "patas": {
                "cor": "#E6D9F5",
                "primitivas": [
                    esfera((-0.72, 1.25, 0.42), (0.26, 0.4, 0.22)),
                    esfera((0.72, 1.25, 0.42), (0.26, 0.4, 0.22)),
                    esfera((-0.42, 0.16, 0.45), (0.34, 0.2, 0.28)),
                    esfera((0.42, 0.16, 0.45), (0.34, 0.2, 0.28)),
                ],
            },
            "laco": {
                "cor": "#F7C9DE",
                "primitivas": [
                    esfera((-0.28, 1.9, 0.5), (0.24, 0.17, 0.1)),
                    esfera((0.28, 1.9, 0.5), (0.24, 0.17, 0.1)),
                    esfera((0, 1.9, 0.52), (0.1, 0.1, 0.1)),
                ],
            },
        }
    )


def bolsa_croche() -> bytes:
    """Bolsa: corpo, fundo, alça e detalhe da aba."""
    return gerar_glb(
        {
            "corpo": {"cor": "#C9A7EB", "primitivas": [caixa((0, 1.1, 0), (1.7, 1.5, 0.6))]},
            "fundo": {"cor": "#9B6FD1", "primitivas": [caixa((0, 0.4, 0), (1.75, 0.22, 0.66))]},
            "alca": {"cor": "#E6D9F5", "primitivas": [toro((0, 2.05, 0), 0.55, 0.07)]},
            "detalhe": {"cor": "#F7C9DE", "primitivas": [caixa((0, 1.78, 0.02), (1.72, 0.3, 0.64))]},
        }
    )


def tapete_croche() -> bytes:
    """Tapete redondo: centro, anel do meio e borda."""
    return gerar_glb(
        {
            "centro": {"cor": "#F7C9DE", "primitivas": [cilindro((0, 0.05, 0), 0.75, 0.09)]},
            "anel": {"cor": "#C9A7EB", "primitivas": [toro((0, 0.05, 0), 1.0, 0.09, plano="xz")]},
            "borda": {"cor": "#9B6FD1", "primitivas": [toro((0, 0.05, 0), 1.3, 0.1, plano="xz")]},
        }
    )


def cesto_organizador() -> bytes:
    """Cestinho aberto: corpo (sem tampa), fundo, borda e alças laterais."""
    return gerar_glb(
        {
            "corpo": {
                "cor": "#C8F0DE",
                "primitivas": [
                    cilindro((0, 0.62, 0), 0.95, 1.2, tampas=False),
                    cilindro((0, 0.05, 0), 0.95, 0.1),  # fundo fechado
                ],
            },
            "borda": {"cor": "#9B6FD1", "primitivas": [toro((0, 1.22, 0), 0.95, 0.09, plano="xz")]},
            "alcas": {
                "cor": "#E6D9F5",
                "primitivas": [
                    caixa((-1.0, 0.9, 0), (0.14, 0.34, 0.5)),
                    caixa((1.0, 0.9, 0), (0.14, 0.34, 0.5)),
                ],
            },
        }
    )


def chaveiro_coracao() -> bytes:
    """Chaveirinho: coração (dois lóbulos + ponta) e argola."""
    return gerar_glb(
        {
            "coracao": {
                "cor": "#F7C9DE",
                "primitivas": [
                    esfera((-0.32, 0.34, 0), (0.44, 0.44, 0.30)),
                    esfera((0.32, 0.34, 0), (0.44, 0.44, 0.30)),
                    # Ponta elíptica: a tampa da base fica escondida dentro dos
                    # lóbulos, sem o disco chapado atravessando o coração.
                    cone((0, 0.40, 0), (0.60, 0.27), 1.05, invertido=True),
                ],
            },
            "argola": {"cor": "#CFD3DE", "primitivas": [toro((0, 0.92, 0), 0.17, 0.05)]},
        }
    )


def porta_copos_flor() -> bytes:
    """Porta-copos florzinha: miolo e seis pétalas."""
    petalas = [
        esfera(
            (math.cos(math.radians(a)) * 0.74, 0.06, math.sin(math.radians(a)) * 0.74),
            (0.40, 0.07, 0.40),
        )
        for a in range(0, 360, 60)
    ]
    return gerar_glb(
        {
            "petalas": {"cor": "#F7C9DE", "primitivas": petalas},
            "miolo": {"cor": "#FBE7A8", "primitivas": [cilindro((0, 0.08, 0), 0.46, 0.14)]},
        }
    )


def manta_bebe() -> bytes:
    """Mantinha: corpo, barrado e franjas nas pontas."""
    franjas = []
    for i in range(-4, 5):
        for lado in (-1, 1):
            franjas.append(caixa((i * 0.24, 0.09, lado * 0.99), (0.09, 0.07, 0.26)))

    return gerar_glb(
        {
            "manta": {"cor": "#C9A7EB", "primitivas": [caixa((0, 0.14, 0), (2.1, 0.15, 1.55))]},
            "barrado": {"cor": "#E6D9F5", "primitivas": [caixa((0, 0.07, 0), (2.3, 0.11, 1.75))]},
            "franja": {"cor": "#FBF6EF", "primitivas": franjas},
        }
    )


MODELOS_DEMONSTRACAO = {
    "coelho-amigurumi": coelho_amigurumi,
    "bolsa-croche": bolsa_croche,
    "tapete-redondo": tapete_croche,
    "cesto-organizador": cesto_organizador,
    "chaveiro-coracao": chaveiro_coracao,
    "porta-copos-flor": porta_copos_flor,
    "manta-bebe": manta_bebe,
}
