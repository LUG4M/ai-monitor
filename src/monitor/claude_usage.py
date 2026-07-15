"""Lectura del uso de tokens de Claude Code.

Claude Code guarda cada conversación como JSONL en ~/.claude/projects/.
Cada mensaje del asistente incluye message.usage con los tokens consumidos.
Este módulo los lee de forma incremental (recuerda el offset de cada archivo)
para que cada refresco cueste casi nada.

Los límites del plan Pro no son públicos, así que la barra de porcentaje se
calibra sola: el 100% es el bloque de 5 h (o la semana) con más uso que se
haya registrado, salvo que el usuario fije un límite en la configuración.
"""

import json
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

CLAUDE_PROJECTS = Path.home() / ".claude" / "projects"
BLOCK_HOURS = 5  # las sesiones del plan Pro funcionan en bloques de 5 horas


def _parse_ts(ts: str) -> float:
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return 0.0


def _short_model(model) -> str:
    """'claude-sonnet-5' -> 'sonnet-5'; descarta ids sintéticos."""
    if not model or model == "<synthetic>":
        return ""
    name = str(model)
    if name.startswith("claude-"):
        name = name[len("claude-"):]
    # quita sufijos de fecha tipo -20251001
    parts = name.rsplit("-", 1)
    if len(parts) == 2 and parts[1].isdigit() and len(parts[1]) == 8:
        name = parts[0]
    return name


class ClaudeUsage:
    def __init__(self) -> None:
        self._offsets: dict[str, int] = {}   # ruta -> bytes ya leídos
        self._seen: set[str] = set()          # claves para no contar duplicados
        self._entries: list[tuple[float, int, str]] = []  # (ts, total, modelo)

    def refresh(self) -> None:
        if not CLAUDE_PROJECTS.is_dir():
            return
        for path in CLAUDE_PROJECTS.glob("*/*.jsonl"):
            key = str(path)
            try:
                size = path.stat().st_size
            except OSError:
                continue
            offset = self._offsets.get(key, 0)
            if size <= offset:
                continue
            try:
                with open(path, "rb") as f:
                    f.seek(offset)
                    chunk = f.read()
                    # si el archivo quedó a mitad de línea, retrocede hasta el
                    # último salto de línea y reintenta en el próximo refresco
                    last_nl = chunk.rfind(b"\n")
                    if last_nl < 0:
                        continue
                    self._offsets[key] = offset + last_nl + 1
                    self._ingest(chunk[: last_nl + 1])
            except OSError:
                continue

    def _ingest(self, data: bytes) -> None:
        for raw in data.split(b"\n"):
            if b'"usage"' not in raw:
                continue
            try:
                rec = json.loads(raw)
            except ValueError:
                continue
            msg = rec.get("message") or {}
            usage = msg.get("usage")
            if not usage or rec.get("type") != "assistant":
                continue
            dedupe = f"{msg.get('id')}:{rec.get('requestId')}"
            if dedupe in self._seen:
                continue
            self._seen.add(dedupe)
            ts = _parse_ts(rec.get("timestamp", ""))
            total = (usage.get("input_tokens", 0)
                     + usage.get("output_tokens", 0)
                     + usage.get("cache_creation_input_tokens", 0)
                     + usage.get("cache_read_input_tokens", 0))
            self._entries.append((ts, total, _short_model(msg.get("model"))))

    # ---- agregados -------------------------------------------------------

    def _blocks(self) -> list[tuple[float, int]]:
        """Agrupa la actividad en bloques de 5 h como hace el plan Pro."""
        blocks: list[tuple[float, int]] = []
        span = BLOCK_HOURS * 3600
        start = 0.0
        total = 0
        for ts, tokens, _ in sorted(self._entries):
            if not start or ts >= start + span:
                if start:
                    blocks.append((start, total))
                # el bloque arranca en la hora en punto del primer mensaje
                start = ts - (ts % 3600)
                total = 0
            total += tokens
        if start:
            blocks.append((start, total))
        return blocks

    def stats(self) -> dict:
        now = time.time()
        blocks = self._blocks()
        span = BLOCK_HOURS * 3600

        session_tokens = 0
        session_ends = None
        if blocks and now < blocks[-1][0] + span:
            session_tokens = blocks[-1][1]
            session_ends = blocks[-1][0] + span
        max_block = max((t for _, t in blocks), default=0)

        week_ago = now - 7 * 86400
        midnight = datetime.now().replace(hour=0, minute=0, second=0,
                                          microsecond=0).timestamp()
        week = today = 0
        weekly_history: dict[int, int] = {}
        models: dict[str, int] = {}
        for ts, tokens, model in self._entries:
            if ts >= week_ago:
                week += tokens
            if ts >= midnight:
                today += tokens
            weekly_history[int(ts // (7 * 86400))] = (
                weekly_history.get(int(ts // (7 * 86400)), 0) + tokens)
            if model:
                models[model] = models.get(model, 0) + tokens
        max_week = max(weekly_history.values(), default=0)
        top_models = sorted(models.items(), key=lambda kv: -kv[1])[:3]

        return {
            "models": top_models,
            "session_tokens": session_tokens,
            "session_ends": session_ends,
            "max_block": max_block,
            "week_tokens": week,
            "max_week": max_week,
            "today_tokens": today,
            "total_tokens": sum(t for _, t, _ in self._entries),
            "messages": len(self._entries),
        }


def fmt_tokens(n: int) -> str:
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f}M"
    if n >= 1_000:
        return f"{n / 1_000:.0f}k"
    return str(n)
