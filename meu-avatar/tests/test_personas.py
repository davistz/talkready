"""Testes offline: não chamam LiveKit nem LemonSlice."""

import re

import pytest
from PIL import Image

import agent


def test_bia_e_padrao(monkeypatch):
    monkeypatch.delenv("PERSONA", raising=False)
    assert agent.escolher_persona().nome == "Bia"


@pytest.mark.parametrize("valor,nome", [("renan", "Renan"), (" RENAN ", "Renan"), ("bia", "Bia")])
def test_persona_por_env(monkeypatch, valor, nome):
    monkeypatch.setenv("PERSONA", valor)
    assert agent.escolher_persona().nome == nome


def test_persona_invalida(monkeypatch):
    monkeypatch.setenv("PERSONA", "zeca")
    with pytest.raises(ValueError, match="bia, renan"):
        agent.escolher_persona()


def test_personas_diferentes():
    bia, renan = agent.PERSONAS["bia"], agent.PERSONAS["renan"]
    assert bia.foto != renan.foto
    assert bia.voz_id != renan.voz_id
    assert bia.personalidade != renan.personalidade


@pytest.mark.parametrize("chave", sorted(agent.PERSONAS))
def test_instrucoes_tem_regras_de_fala(chave):
    p = agent.PERSONAS[chave]
    texto = p.instrucoes()
    assert p.nome in texto
    assert "português do Brasil" in texto
    assert "emojis" in texto and "por extenso" in texto
    # As próprias instruções não devem ensinar o modelo a usar emoji.
    assert not re.search(r"[\U0001F300-\U0001FAFF]", texto)


def test_genero_do_papel():
    assert "Bia, uma assistente" in agent.PERSONAS["bia"].instrucoes()
    assert "Renan, um assistente" in agent.PERSONAS["renan"].instrucoes()


@pytest.mark.parametrize("chave", sorted(agent.PERSONAS))
def test_saudacao_pede_nome(chave):
    p = agent.PERSONAS[chave]
    assert p.nome in p.saudacao


def test_foto_ausente(tmp_path, monkeypatch):
    monkeypatch.setattr(agent, "BASE_DIR", tmp_path)
    with pytest.raises(FileNotFoundError, match="vertical"):
        agent.carregar_foto(agent.PERSONAS["bia"])


def test_foto_carrega_em_rgb(tmp_path, monkeypatch):
    (tmp_path / "avatares").mkdir()
    Image.new("RGBA", (368, 560), (200, 150, 120, 255)).save(tmp_path / "avatares" / "bia.png")
    monkeypatch.setattr(agent, "BASE_DIR", tmp_path)
    p = agent.Persona(**{**agent.PERSONAS["bia"].__dict__, "foto": "avatares/bia.png"})
    img = agent.carregar_foto(p)
    assert img.mode == "RGB" and img.size == (368, 560)


@pytest.mark.parametrize("valor,esperado", [("15", 900.0), ("0", None), ("x", 900.0), ("2.5", 150.0)])
def test_limite_sessao(monkeypatch, valor, esperado):
    monkeypatch.setenv("MAX_SESSION_MINUTES", valor)
    assert agent.limite_sessao_s() == esperado


def test_idle_timeout():
    assert agent.IDLE_TIMEOUT_S == 300


def test_modelos_do_briefing():
    assert agent.STT_MODEL == "deepgram/nova-3"
    assert agent.LLM_MODEL == "openai/gpt-5.4-mini"
    assert agent.TTS_MODEL == "gradium/default"
    assert agent.IDIOMA == "pt-BR"
