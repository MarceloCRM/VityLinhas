"""
Gerador de modelos `.glb` simples, sem dependências externas.

Serve para criar as peças de demonstração do catálogo: cada parte vira um mesh
com **nome próprio** dentro do arquivo, que é exatamente o que o admin cadastra
em `ParteProduto.mesh_id_no_modelo` e o que o `viewer3d.js` procura para trocar
a cor em tempo real.

Não é um modelador 3D — é o mínimo para o fluxo funcionar de ponta a ponta com
peças reconhecíveis (esferas, caixas, toros e cilindros).
"""

from __future__ import annotations

import json
import math
import struct

Vetor = tuple[float, float, float]


# ---------------------------------------------------------------------------
# Primitivas geométricas
# ---------------------------------------------------------------------------
def esfera(centro: Vetor = (0, 0, 0), raios: Vetor = (1, 1, 1), segmentos=24, aneis=16):
    """Esfera/elipsoide com o centro e os raios já aplicados nos vértices."""
    posicoes, normais, indices = [], [], []
    cx, cy, cz = centro
    rx, ry, rz = raios

    for i in range(aneis + 1):
        theta = math.pi * i / aneis
        sin_t, cos_t = math.sin(theta), math.cos(theta)
        for j in range(segmentos + 1):
            phi = 2 * math.pi * j / segmentos
            nx, ny, nz = sin_t * math.cos(phi), cos_t, sin_t * math.sin(phi)
            posicoes.append((cx + nx * rx, cy + ny * ry, cz + nz * rz))
            normais.append(_normalizar((nx / rx, ny / ry, nz / rz)))

    for i in range(aneis):
        for j in range(segmentos):
            a = i * (segmentos + 1) + j
            b = a + segmentos + 1
            indices += [a, b, a + 1, b, b + 1, a + 1]

    return posicoes, normais, indices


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

    posicoes, normais, indices = [], [], []
    for normal, cantos in faces:
        base = len(posicoes)
        for x, y, z in cantos:
            posicoes.append((cx + x, cy + y, cz + z))
            normais.append(normal)
        indices += [base, base + 1, base + 2, base, base + 2, base + 3]

    return posicoes, normais, indices


def toro(centro: Vetor = (0, 0, 0), raio=1.0, tubo=0.2, segmentos=32, aneis=16, plano="xy"):
    """Toro — usado para alças de bolsa e bordas de tapete."""
    posicoes, normais, indices = [], [], []
    cx, cy, cz = centro

    for i in range(aneis + 1):
        u = 2 * math.pi * i / aneis
        for j in range(segmentos + 1):
            v = 2 * math.pi * j / segmentos
            eixo = (raio + tubo * math.cos(v))
            px, py, pz = eixo * math.cos(u), eixo * math.sin(u), tubo * math.sin(v)
            nx, ny, nz = math.cos(v) * math.cos(u), math.cos(v) * math.sin(u), math.sin(v)

            if plano == "xz":  # deitado (tapete)
                px, py, pz = px, pz, py
                nx, ny, nz = nx, nz, ny

            posicoes.append((cx + px, cy + py, cz + pz))
            normais.append(_normalizar((nx, ny, nz)))

    for i in range(aneis):
        for j in range(segmentos):
            a = i * (segmentos + 1) + j
            b = a + segmentos + 1
            indices += [a, b, a + 1, b, b + 1, a + 1]

    return posicoes, normais, indices


def cilindro(centro: Vetor = (0, 0, 0), raio=1.0, altura=0.2, segmentos=32):
    """Cilindro com tampas — base de tapetes e potinhos."""
    posicoes, normais, indices = [], [], []
    cx, cy, cz = centro
    meia = altura / 2

    # Lateral
    for j in range(segmentos + 1):
        a = 2 * math.pi * j / segmentos
        nx, nz = math.cos(a), math.sin(a)
        posicoes += [(cx + nx * raio, cy - meia, cz + nz * raio),
                     (cx + nx * raio, cy + meia, cz + nz * raio)]
        normais += [(nx, 0, nz), (nx, 0, nz)]
    for j in range(segmentos):
        a = j * 2
        indices += [a, a + 2, a + 1, a + 1, a + 2, a + 3]

    # Tampas
    for sinal, normal in ((1, (0, 1, 0)), (-1, (0, -1, 0))):
        centro_idx = len(posicoes)
        posicoes.append((cx, cy + sinal * meia, cz))
        normais.append(normal)
        inicio = len(posicoes)
        for j in range(segmentos + 1):
            a = 2 * math.pi * j / segmentos
            posicoes.append((cx + math.cos(a) * raio, cy + sinal * meia, cz + math.sin(a) * raio))
            normais.append(normal)
        for j in range(segmentos):
            if sinal > 0:
                indices += [centro_idx, inicio + j, inicio + j + 1]
            else:
                indices += [centro_idx, inicio + j + 1, inicio + j]

    return posicoes, normais, indices


def _normalizar(vetor: Vetor) -> Vetor:
    x, y, z = vetor
    tamanho = math.sqrt(x * x + y * y + z * z) or 1.0
    return (x / tamanho, y / tamanho, z / tamanho)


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
                    "roughnessFactor": 0.92,
                },
                "doubleSided": False,
            }
        )

        primitivas = []
        for posicoes, normais, indices in dados["primitivas"]:
            idx_pos = _adicionar_acessor(
                binario, views, acessores,
                dados=_empacotar_vec3(posicoes), tipo="VEC3",
                componente=5126, contagem=len(posicoes), alvo=34962,
                minimo=[min(p[i] for p in posicoes) for i in range(3)],
                maximo=[max(p[i] for p in posicoes) for i in range(3)],
            )
            idx_norm = _adicionar_acessor(
                binario, views, acessores,
                dados=_empacotar_vec3(normais), tipo="VEC3",
                componente=5126, contagem=len(normais), alvo=34962,
            )
            idx_ind = _adicionar_acessor(
                binario, views, acessores,
                dados=struct.pack(f"<{len(indices)}H", *indices), tipo="SCALAR",
                componente=5123, contagem=len(indices), alvo=34963,
            )
            primitivas.append(
                {
                    "attributes": {"POSITION": idx_pos, "NORMAL": idx_norm},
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


def _empacotar_vec3(valores) -> bytes:
    plano = [c for v in valores for c in v]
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
    """Cestinho: corpo, borda e alças laterais."""
    return gerar_glb(
        {
            "corpo": {"cor": "#C8F0DE", "primitivas": [cilindro((0, 0.62, 0), 0.95, 1.2, segmentos=40)]},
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


MODELOS_DEMONSTRACAO = {
    "coelho-amigurumi": coelho_amigurumi,
    "bolsa-croche": bolsa_croche,
    "tapete-redondo": tapete_croche,
    "cesto-organizador": cesto_organizador,
}
