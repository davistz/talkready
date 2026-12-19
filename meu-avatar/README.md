# meu-avatar — assistente virtual com avatar em vídeo

Uma chamada de vídeo com uma IA: você fala, ela escuta, pensa e responde em vídeo, com lip sync, em português do Brasil. Dois agentes prontos: **Bia** (padrão, simpática e animada) e **Renan** (calmo e direto).

| Peça | Escolha |
|---|---|
| Orquestração | LiveKit Agents (Python) |
| Ouvido (STT) | Deepgram Nova-3, pt-BR — LiveKit Inference |
| Cérebro (LLM) | OpenAI GPT-5.4 mini — LiveKit Inference |
| Voz (TTS) | Gradium, pt-BR — LiveKit Inference |
| Rosto | LemonSlice (avatar a partir de uma foto) |
| Transporte | WebRTC, LiveKit Cloud (plano grátis) |

## Do zero até a primeira conversa

1. Crie conta no [LiveKit Cloud](https://cloud.livekit.io) (grátis) e na LemonSlice; gere a API key da LemonSlice.
2. Instale o [uv](https://docs.astral.sh/uv/) e o LiveKit CLI:
   - Windows: `winget install LiveKit.LiveKitCLI`
   - Mac: `brew install livekit-cli`
3. Autentique e prepare o projeto (nesta pasta):
   ```bash
   lk cloud auth
   uv sync
   cp .env.example .env.local   # PowerShell: copy .env.example .env.local
   ```
   Preencha `LIVEKIT_URL`, `LIVEKIT_API_KEY` e `LIVEKIT_API_SECRET` com os dados do projeto no LiveKit Cloud (Settings → API Keys).
   > Alternativa do briefing: `lk agent init meu-avatar --template agent-starter-python`, `uv add "livekit-agents[lemonslice]~=1.8"` e trocar o `agent.py` gerado por este.
4. No `.env.local`, adicione `LEMONSLICE_API_KEY` e `PERSONA` (veja `.env.example`).
5. As fotos `avatares/bia.jpg` e `avatares/renan.jpg` já vêm prontas (rostos fictícios). Se trocar, confira com `uv run python checar_foto.py`.
6. Rode `lk agent dev` (ou `uv run python agent.py dev`), abra o link do **Agent Console** e clique em **Start a session**.

Trocar de agente:
- Mac/Linux: `PERSONA=renan lk agent dev`
- PowerShell: `$env:PERSONA="renan"; lk agent dev`

## Estrutura

```
meu-avatar/
  agent.py          # pipeline + dicionário PERSONAS
  checar_foto.py    # valida as fotos para a LemonSlice
  .env.local        # LIVEKIT_*, LEMONSLICE_API_KEY, PERSONA (não vai pro git)
  .env.example
  CLAUDE.md         # contexto para o Claude Code
  avatares/         # bia.jpg, renan.jpg (rostos fictícios gerados por IA)
  tests/            # uv run pytest (offline)
```

## Criar um novo agente

Coloque a foto em `avatares/` e copie um bloco `Persona` em `PERSONAS` no `agent.py`: nome, foto, id da voz Gradium, personalidade, `papel` ("um"/"uma assistente virtual"), dicas de expressão (`expressao` enquanto fala, `expressao_ociosa` enquanto escuta) e saudação.

## Como os requisitos são atendidos

| Requisito | Onde |
|---|---|
| Latência ~1 s | STT/LLM/TTS em streaming, LLM mini, `preemptive_generation`; tempos de cada etapa no log (`metrics_collected`) |
| Interrupção | `turn_handling`: `TurnDetector` + `interruption.enabled` |
| Sem áudio antes do rosto | espera o participante do avatar entrar antes de `session.start` |
| pt-BR ponta a ponta | STT/TTS com `pt-BR` e instruções em português |
| Nada de emoji/lista lida em voz alta | `REGRAS_DE_FALA` + `tts_text_transforms` (`filter_markdown`, `filter_emoji`) |
| Avatar não sai no silêncio | `idle_timeout=300` e `user_away_timeout=None` |
| Custo controlado | `MAX_SESSION_MINUTES` (padrão 15) encerra a conversa com despedida |

## Checklist de aceite (conversa real de 5 minutos)

- [ ] `lk agent dev` sobe sem erro e o Agent Console conecta
- [ ] O avatar aparece em vídeo, com a foto do agente escolhido
- [ ] O agente cumprimenta em português e diz o nome
- [ ] Entende minha fala sem eu repetir
- [ ] Responde em até ~1 s depois que paro de falar
- [ ] Lip sync sem atraso perceptível
- [ ] Para de falar quando interrompo
- [ ] Trocar `PERSONA` muda foto, voz e personalidade
- [ ] Nenhuma resposta lê emoji, lista ou símbolo
- [ ] Avatar continua na sala depois de 1 minuto em silêncio

## Cuidados

- Custo por minuto (LemonSlice + LiveKit Inference): confirme os preços atuais antes de abrir para outras pessoas.
- Rosto/voz de pessoa real: autorização por escrito.
- LGPD: conversas não são gravadas; o agente diz que é uma IA se perguntarem.

## Próximos passos (fora do MVP)

App próprio, escolha de agente na interface, upload de fotos, memória entre conversas, ferramentas (agenda, e-mail, busca) e troca para Claude via plugin Anthropic.
