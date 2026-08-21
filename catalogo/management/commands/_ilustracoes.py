"""
Ilustrações de demonstração para o catálogo.

Gera imagens de produto simples (silhueta da peça + textura de pontinhos de
crochê) para o catálogo não ficar vazio antes das fotos reais. Nada aqui é usado
em produção — assim que a artesã sobe as fotos, essas imagens são substituídas.
"""

from __future__ import annotations

import math
import random

from PIL import Image, ImageDraw, ImageFilter

TAMANHO = 900


def gerar_imagem(tipo: str, cores: list[str], semente: int = 0) -> Image.Image:
    random.seed(semente)
    imagem = Image.new("RGB", (TAMANHO, TAMANHO), "#FBF8FE")
    _fundo(imagem)

    desenho = ImageDraw.Draw(imagem, "RGBA")
    formas = {
        "amigurumi": _amigurumi,
        "bolsa": _bolsa,
        "tapete": _tapete,
        "cesto": _cesto,
        "plano": _plano,
    }
    formas.get(tipo, _plano)(desenho, cores)

    _textura_pontos(imagem)
    return imagem


# ---------------------------------------------------------------------------
def _fundo(imagem: Image.Image) -> None:
    """Halo pastel suave atrás da peça."""
    halo = Image.new("RGB", (TAMANHO, TAMANHO), "#FBF8FE")
    desenho = ImageDraw.Draw(halo)
    desenho.ellipse(
        (TAMANHO * 0.08, TAMANHO * 0.08, TAMANHO * 0.92, TAMANHO * 0.92),
        fill="#F1E9FB",
    )
    imagem.paste(halo.filter(ImageFilter.GaussianBlur(60)), (0, 0))


def _textura_pontos(imagem: Image.Image) -> None:
    """Pontinhos em V, lembrando a trama do crochê."""
    camada = Image.new("RGBA", imagem.size, (0, 0, 0, 0))
    desenho = ImageDraw.Draw(camada)
    passo = 26
    for y in range(0, TAMANHO, passo):
        deslocamento = (passo // 2) if (y // passo) % 2 else 0
        for x in range(-passo, TAMANHO + passo, passo):
            px = x + deslocamento
            desenho.line(
                [(px, y + 10), (px + 7, y), (px + 14, y + 10)],
                fill=(255, 255, 255, 34),
                width=2,
            )
    imagem.paste(Image.alpha_composite(imagem.convert("RGBA"), camada).convert("RGB"), (0, 0))


def _elipse(desenho, centro, raios, cor):
    cx, cy = centro
    rx, ry = raios
    desenho.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), fill=cor)


def _sombra(desenho, centro, raios):
    _elipse(desenho, centro, raios, (155, 111, 209, 40))


# ---------------------------------------------------------------------------
def _amigurumi(desenho, cores):
    corpo, secundaria, detalhe = _cores(cores, 3)
    c = TAMANHO / 2

    _sombra(desenho, (c, TAMANHO * 0.86), (TAMANHO * 0.28, TAMANHO * 0.05))
    # orelhas
    _elipse(desenho, (c - 105, TAMANHO * 0.24), (48, 118), secundaria)
    _elipse(desenho, (c + 105, TAMANHO * 0.24), (48, 118), secundaria)
    # corpo e cabeça
    _elipse(desenho, (c, TAMANHO * 0.66), (215, 195), corpo)
    _elipse(desenho, (c, TAMANHO * 0.40), (175, 165), corpo)
    # patinhas
    _elipse(desenho, (c - 175, TAMANHO * 0.78), (72, 52), secundaria)
    _elipse(desenho, (c + 175, TAMANHO * 0.78), (72, 52), secundaria)
    # focinho e olhos
    _elipse(desenho, (c, TAMANHO * 0.46), (62, 46), detalhe)
    _elipse(desenho, (c - 62, TAMANHO * 0.38), (15, 18), (74, 59, 92, 255))
    _elipse(desenho, (c + 62, TAMANHO * 0.38), (15, 18), (74, 59, 92, 255))
    # lacinho
    _elipse(desenho, (c - 60, TAMANHO * 0.55), (44, 30), detalhe)
    _elipse(desenho, (c + 60, TAMANHO * 0.55), (44, 30), detalhe)
    _elipse(desenho, (c, TAMANHO * 0.55), (20, 20), detalhe)


def _bolsa(desenho, cores):
    corpo, alca, detalhe = _cores(cores, 3)
    c = TAMANHO / 2

    _sombra(desenho, (c, TAMANHO * 0.87), (TAMANHO * 0.26, TAMANHO * 0.04))
    desenho.arc((c - 150, TAMANHO * 0.16, c + 150, TAMANHO * 0.62), 180, 360, fill=alca, width=26)
    desenho.rounded_rectangle(
        (c - 235, TAMANHO * 0.40, c + 235, TAMANHO * 0.83), radius=52, fill=corpo
    )
    desenho.rounded_rectangle(
        (c - 235, TAMANHO * 0.40, c + 235, TAMANHO * 0.50), radius=32, fill=detalhe
    )
    for i in range(-3, 4):
        x = c + i * 60
        desenho.line([(x, TAMANHO * 0.53), (x, TAMANHO * 0.80)], fill=(255, 255, 255, 55), width=6)


def _tapete(desenho, cores):
    borda, meio, centro = _cores(cores, 3)
    c = TAMANHO / 2

    _sombra(desenho, (c, TAMANHO * 0.58), (300, 250))
    _elipse(desenho, (c, TAMANHO * 0.52), (300, 250), borda)
    _elipse(desenho, (c, TAMANHO * 0.52), (215, 178), meio)
    _elipse(desenho, (c, TAMANHO * 0.52), (120, 100), centro)
    for angulo in range(0, 360, 15):
        rad = math.radians(angulo)
        desenho.line(
            [
                (c + math.cos(rad) * 300, TAMANHO * 0.52 + math.sin(rad) * 250),
                (c + math.cos(rad) * 330, TAMANHO * 0.52 + math.sin(rad) * 276),
            ],
            fill=borda,
            width=14,
        )


def _cesto(desenho, cores):
    corpo, borda, alca = _cores(cores, 3)
    c = TAMANHO / 2

    _sombra(desenho, (c, TAMANHO * 0.85), (TAMANHO * 0.25, TAMANHO * 0.04))
    desenho.rounded_rectangle((c - 215, TAMANHO * 0.38, c + 215, TAMANHO * 0.82), radius=46, fill=corpo)
    _elipse(desenho, (c, TAMANHO * 0.38), (215, 58), borda)
    _elipse(desenho, (c - 235, TAMANHO * 0.58), (36, 52), alca)
    _elipse(desenho, (c + 235, TAMANHO * 0.58), (36, 52), alca)
    for i in range(4):
        y = TAMANHO * (0.48 + i * 0.08)
        desenho.line([(c - 195, y), (c + 195, y)], fill=(255, 255, 255, 50), width=8)


def _plano(desenho, cores):
    principal, secundaria, detalhe = _cores(cores, 3)
    c = TAMANHO / 2

    _sombra(desenho, (c, TAMANHO * 0.84), (250, 40))
    desenho.rounded_rectangle((c - 250, c - 220, c + 250, c + 220), radius=60, fill=principal)
    for i in range(-2, 3):
        _elipse(desenho, (c + i * 110, c), (46, 46), secundaria if i % 2 else detalhe)


def _cores(cores: list[str], quantidade: int):
    padrao = ["#C9A7EB", "#E6D9F5", "#F7C9DE"]
    escolhidas = (list(cores) + padrao)[:quantidade]
    return [_rgb(cor) for cor in escolhidas]


def _rgb(hexadecimal: str):
    hexadecimal = hexadecimal.lstrip("#")
    return tuple(int(hexadecimal[i:i + 2], 16) for i in (0, 2, 4)) + (255,)
