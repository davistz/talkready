"""Confere se as fotos dos agentes servem para a LemonSlice.

Uso:  uv run python checar_foto.py            (todas as personas)
      uv run python checar_foto.py renan
"""

from __future__ import annotations

import sys

from PIL import Image

import agent

ALVO_W, ALVO_H = 368, 560  # saída de vídeo da LemonSlice
ALVO_PROPORCAO = ALVO_W / ALVO_H
MIN_LADO = 512


def avaliar(img: Image.Image) -> list[str]:
    """Devolve avisos. Lista vazia = foto ok."""
    avisos: list[str] = []
    w, h = img.size
    if w >= h:
        avisos.append(
            f"foto horizontal ou quadrada ({w}x{h}); use vertical, ela será cortada pelo centro"
        )
    proporcao = w / h
    if abs(proporcao - ALVO_PROPORCAO) > 0.12:
        avisos.append(
            f"proporção {proporcao:.2f} longe de {ALVO_PROPORCAO:.2f} (368x560); "
            "confira se o rosto fica no centro depois do corte"
        )
    if min(w, h) < MIN_LADO:
        avisos.append(f"resolução baixa ({w}x{h}); prefira pelo menos {MIN_LADO}px no menor lado")
    return avisos


def main(args: list[str]) -> int:
    chaves = args or sorted(agent.PERSONAS)
    falhou = False
    for chave in chaves:
        persona = agent.escolher_persona(chave)
        try:
            img = agent.carregar_foto(persona)
        except FileNotFoundError as e:
            print(f"[ERRO] {persona.nome}: {e}")
            falhou = True
            continue
        avisos = avaliar(img)
        if avisos:
            print(f"[AVISO] {persona.nome} ({persona.foto}):")
            for a in avisos:
                print(f"   - {a}")
        else:
            print(f"[OK] {persona.nome} ({persona.foto}) {img.size[0]}x{img.size[1]}")
    print("\nLembrete: rosto de frente, boca visível, boa luz e autorização de quem aparece.")
    return 1 if falhou else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
