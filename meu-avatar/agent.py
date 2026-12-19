"""Assistente virtual com avatar em vídeo, em português do Brasil.

Pipeline: Deepgram Nova-3 (STT) -> GPT-5.4 mini (LLM) -> Gradium (TTS), tudo via
LiveKit Inference, e LemonSlice gerando o rosto a partir de uma única foto.

Rodar:  lk agent dev            (agente padrão: Bia)
        PERSONA=renan lk agent dev
"""

from __future__ import annotations

import asyncio
import logging
import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv
from livekit import rtc
from livekit.agents import (
    Agent,
    AgentServer,
    AgentSession,
    JobContext,
    JobProcess,
    cli,
    inference,
    metrics,
)
from livekit.agents.voice import MetricsCollectedEvent
from livekit.plugins import lemonslice
from PIL import Image

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env.local")

logger = logging.getLogger("meu-avatar")

# --------------------------------------------------------------------------- #
# Regras de fala comuns a todos os agentes
# --------------------------------------------------------------------------- #
REGRAS_DE_FALA = """
Regras de fala, valem sempre:
- Fale sempre em português do Brasil, de forma natural, como numa chamada de vídeo.
- Responda em duas ou três frases curtas. Só se estenda se a pessoa pedir.
- Nunca use emojis, listas, marcadores, markdown, asteriscos ou símbolos. Tudo o que você escreve vai ser lido em voz alta.
- Escreva números, datas, horas e valores por extenso, como se falam. Por exemplo: "duas e meia da tarde", "cento e vinte reais", "dez por cento".
- Não leia links nem endereços de e-mail letra por letra; descreva de forma falada.
- Se não entender o que a pessoa disse, peça para repetir de um jeito simples.
- Se a pessoa te interromper, pare, escute e responda ao que ela disse agora.
- Você é uma inteligência artificial. Se perguntarem, diga isso com naturalidade.
- Você ainda não tem acesso a agenda, e-mail, internet ou memória de conversas anteriores. Se pedirem algo assim, diga que ainda não consegue e ofereça ajuda de outro jeito.
""".strip()


@dataclass(frozen=True)
class Persona:
    """Uma foto, uma voz e uma personalidade."""

    nome: str
    foto: str  # caminho relativo a BASE_DIR
    voz_id: str  # id da voz na Gradium
    personalidade: str
    expressao: str  # agent_prompt da LemonSlice (enquanto fala)
    expressao_ociosa: str  # agent_idle_prompt da LemonSlice (enquanto escuta)
    saudacao: str  # instrução da primeira fala
    papel: str = "uma assistente virtual"  # "um assistente virtual" para voz masculina

    def instrucoes(self) -> str:
        return (
            f"Você é {self.nome}, {self.papel} que conversa por vídeo e voz "
            f"e ajuda a pessoa com o que ela precisar no dia a dia.\n\n"
            f"Personalidade: {self.personalidade}\n\n{REGRAS_DE_FALA}"
        )


# Para criar um novo agente: coloque a foto em avatares/ e copie um bloco.
PERSONAS: dict[str, Persona] = {
    "bia": Persona(
        nome="Bia",
        foto="avatares/bia.jpg",
        voz_id="uCqxlQCKi8sPHwG2",  # Bianca
        personalidade=(
            "simpática, animada e calorosa. Fala com energia, sorri na voz, "
            "comemora as conquistas da pessoa e usa um tom leve e próximo, sem exagero."
        ),
        expressao=(
            "Friendly and cheerful young woman, expressive face, smiles often, "
            "natural head movement and light hand gestures while talking."
        ),
        expressao_ociosa=(
            "Listening attentively with a soft smile, small nods, relaxed posture."
        ),
        saudacao=(
            "Cumprimente a pessoa com simpatia, diga que você é a Bia "
            "e pergunte em que pode ajudar hoje. Uma ou duas frases."
        ),
    ),
    "renan": Persona(
        nome="Renan",
        foto="avatares/renan.jpg",
        voz_id="ZZBDmAcLvpNP7vT0",  # Renan
        personalidade=(
            "calmo, direto e objetivo. Vai ao ponto, explica com clareza, "
            "evita rodeios e mantém um tom sereno e seguro."
        ),
        expressao=(
            "Calm and composed man, serene expression, steady gaze, "
            "minimal gestures, subtle head movement while talking."
        ),
        expressao_ociosa="Listening calmly, still posture, occasional slow nod.",
        papel="um assistente virtual",
        saudacao=(
            "Cumprimente a pessoa de forma tranquila, diga que você é o Renan "
            "e pergunte em que pode ajudar. Uma frase curta."
        ),
    ),
}

PERSONA_PADRAO = "bia"

# Pipeline (LiveKit Inference, sem chaves próprias)
STT_MODEL = "deepgram/nova-3"
LLM_MODEL = "openai/gpt-5.4-mini"
TTS_MODEL = "gradium/default"
IDIOMA = "pt-BR"

# Avatar
IDLE_TIMEOUT_S = 300  # avatar não sai no meio da conversa
AVATAR_JOIN_TIMEOUT_S = 30.0


def escolher_persona(nome: str | None = None) -> Persona:
    """Lê PERSONA do ambiente (ou do argumento). Cai na Bia se vier vazio."""
    chave = (nome if nome is not None else os.getenv("PERSONA", "")).strip().lower()
    if not chave:
        chave = PERSONA_PADRAO
    if chave not in PERSONAS:
        opcoes = ", ".join(sorted(PERSONAS))
        raise ValueError(f"PERSONA '{chave}' não existe. Opções: {opcoes}")
    return PERSONAS[chave]


def carregar_foto(persona: Persona) -> Image.Image:
    caminho = BASE_DIR / persona.foto
    if not caminho.exists():
        raise FileNotFoundError(
            f"Foto de {persona.nome} não encontrada em {caminho}. "
            "Coloque uma foto vertical, rosto de frente e boca visível."
        )
    foto = Image.open(caminho)
    foto.load()
    return foto.convert("RGB")


def limite_sessao_s() -> float | None:
    """MAX_SESSION_MINUTES no .env.local limita o custo por conversa (0 = sem limite)."""
    valor = os.getenv("MAX_SESSION_MINUTES", "15").strip()
    try:
        minutos = float(valor)
    except ValueError:
        return 15 * 60.0
    return minutos * 60.0 if minutos > 0 else None


class Assistente(Agent):
    def __init__(self, persona: Persona) -> None:
        super().__init__(instructions=persona.instrucoes())
        self.persona = persona


server = AgentServer()


def prewarm(proc: JobProcess) -> None:
    proc.userdata["vad"] = inference.VAD()


server.setup_fnc = prewarm


@server.rtc_session()
async def entrypoint(ctx: JobContext) -> None:
    persona = escolher_persona()
    ctx.log_context_fields = {"room": ctx.room.name, "persona": persona.nome}
    logger.info("iniciando sessão com %s", persona.nome)

    session = AgentSession(
        stt=inference.STT(model=STT_MODEL, language=IDIOMA),
        llm=inference.LLM(model=LLM_MODEL),
        tts=inference.TTS(model=TTS_MODEL, voice=persona.voz_id, language=IDIOMA),
        vad=ctx.proc.userdata["vad"],
        turn_handling={
            # Detector de fim de fala do LiveKit: entende pausas no meio da frase.
            "turn_detection": inference.TurnDetector(),
            # Interromper o avatar quando eu falo.
            "interruption": {"enabled": True, "min_duration": 0.4},
            # Começa a pensar antes do fim da fala, para ficar perto de 1 s.
            "preemptive_generation": {"enabled": True},
        },
        # Rede de segurança: tira markdown e emoji antes do TTS.
        tts_text_transforms=["filter_markdown", "filter_emoji"],
        # Silêncio não encerra a conversa.
        user_away_timeout=None,
    )

    # Medir tempo de cada etapa (STT, LLM, TTS) no log, para caçar latência.
    @session.on("metrics_collected")
    def _on_metrics(ev: MetricsCollectedEvent) -> None:
        metrics.log_metrics(ev.metrics)

    await ctx.connect()

    # Avatar LemonSlice a partir de uma única foto.
    avatar = lemonslice.AvatarSession(
        agent_image=carregar_foto(persona),
        agent_prompt=persona.expressao,
        agent_idle_prompt=persona.expressao_ociosa,
        idle_timeout=IDLE_TIMEOUT_S,
        avatar_participant_name=persona.nome,
    )
    await avatar.start(session, room=ctx.room)

    # Sem áudio antes do rosto: espera o avatar entrar na sala.
    try:
        await asyncio.wait_for(
            ctx.wait_for_participant(
                identity=avatar.avatar_identity,
                kind=rtc.ParticipantKind.PARTICIPANT_KIND_AGENT,
            ),
            timeout=AVATAR_JOIN_TIMEOUT_S,
        )
    except asyncio.TimeoutError:
        logger.warning("avatar não entrou em %.0f s; seguindo assim mesmo", AVATAR_JOIN_TIMEOUT_S)

    await session.start(agent=Assistente(persona), room=ctx.room)

    session.generate_reply(instructions=persona.saudacao)

    # Limite de duração por sessão (controle de custo).
    limite = limite_sessao_s()
    if limite:

        async def _encerrar_por_tempo() -> None:
            await asyncio.sleep(limite)
            logger.info("limite de %.0f min atingido, encerrando", limite / 60)
            handle = session.generate_reply(
                instructions=(
                    "Avise com gentileza que o tempo desta conversa acabou "
                    "e se despeça em uma frase."
                ),
                allow_interruptions=False,
            )
            await handle
            ctx.shutdown(reason="limite de duração da sessão")

        tarefa = asyncio.create_task(_encerrar_por_tempo())

        async def _cancelar() -> None:
            tarefa.cancel()

        ctx.add_shutdown_callback(_cancelar)


if __name__ == "__main__":
    cli.run_app(server)
