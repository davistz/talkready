# meu-avatar — contexto para o Claude Code

Assistente virtual que aparece como pessoa em vídeo e conversa por voz em pt-BR, resposta em ~1 s.

## Stack
- LiveKit Agents (Python, `livekit-agents[lemonslice]~=1.8`), rodando com `lk agent dev`.
- STT `deepgram/nova-3` (pt-BR), LLM `openai/gpt-5.4-mini`, TTS `gradium/default` + id da voz — todos via LiveKit Inference (sem chave própria).
- Avatar: plugin LemonSlice (`LEMONSLICE_API_KEY`), gerado de uma foto local (`agent_image`).
- Fim de fala: `inference.TurnDetector()` em `turn_handling`; interrupção ligada.

## Arquivos
- `agent.py`: pipeline + dicionário `PERSONAS` (Bia padrão, Renan). Persona escolhida por `PERSONA` no ambiente.
- `checar_foto.py`: valida fotos em `avatares/`.
- `tests/`: testes offline (`uv run pytest`). Não chamam rede.

## Regras
- Toda fala do agente é lida em voz alta: nada de emoji, lista, markdown ou símbolo; números por extenso; 2–3 frases. Essas regras ficam em `REGRAS_DE_FALA`.
- Ordem no entrypoint: `ctx.connect()` → `avatar.start()` → esperar o participante do avatar → `session.start()` → saudação. Não inverter (evita áudio antes do rosto).
- `idle_timeout=300` no avatar e `user_away_timeout=None` na sessão: silêncio não derruba a conversa.
- `MAX_SESSION_MINUTES` limita custo por conversa.
- Novo agente: foto em `avatares/` + novo bloco `Persona` em `PERSONAS`. Ajuste `papel` ("um"/"uma assistente virtual").
- Trocar provedor de avatar: só o bloco `lemonslice.AvatarSession`.
- Usar Claude como LLM: plugin `livekit-agents[anthropic]` + `ANTHROPIC_API_KEY` (LiveKit Inference não serve Anthropic).
- Não gravar conversas (LGPD) no MVP.
