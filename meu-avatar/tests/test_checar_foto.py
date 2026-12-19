from PIL import Image

import checar_foto


def test_foto_vertical_boa():
    assert checar_foto.avaliar(Image.new("RGB", (736, 1120))) == []


def test_foto_horizontal():
    avisos = checar_foto.avaliar(Image.new("RGB", (1920, 1080)))
    assert any("horizontal" in a for a in avisos)


def test_foto_pequena():
    avisos = checar_foto.avaliar(Image.new("RGB", (184, 280)))
    assert any("resolução" in a for a in avisos)
