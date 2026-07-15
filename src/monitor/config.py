"""Carga y guardado de la configuración del usuario en %APPDATA%/ai-monitor."""

import json
import os
from pathlib import Path

CONFIG_DIR = Path(os.environ.get("APPDATA", Path.home())) / "ai-monitor"
CONFIG_FILE = CONFIG_DIR / "config.json"

DEFAULTS = {
    "opacity": 0.85,           # 0.3 - 1.0
    "theme": "oscuro",
    "scale": 1.0,              # 0.85 (S), 1.0 (M), 1.2 (L)
    "always_on_top": True,
    "position": None,          # [x, y] en pantalla
    "ollama_url": "http://localhost:11434",
    "gpu_total_gb": 4.0,       # VRAM total de la GPU
    "session_limit_tokens": None,   # None = auto (bloque histórico más alto)
    "weekly_limit_tokens": None,    # None = auto
    "bar_color": None,              # None = colores del tema; o un hex
    "claude_poll_s": 30,
    "ollama_poll_s": 5,
}

# Colores elegibles para las barras (clic derecho -> Color de barras)
BAR_COLORS = {
    "Azul claro": "#7ec8ff",
    "Azul": "#3d8bfd",
    "Verde": "#5fd39a",
    "Naranja": "#f0a35e",
    "Rosa": "#f286c4",
    "Morado": "#bb86fc",
    "Amarillo": "#e6c455",
}

THEMES = {
    "oscuro":  {"bg": "#16161e", "panel": "#1f2029", "fg": "#e6e6ef", "dim": "#8a8fa3",
                "bar_bg": "#2b2d3a", "claude": "#d97757", "ollama": "#4fa3ff",
                "ok": "#4caf7d", "warn": "#e0b341", "err": "#e05d5d"},
    "claro":   {"bg": "#f2f2f7", "panel": "#ffffff", "fg": "#1c1c26", "dim": "#6d7183",
                "bar_bg": "#e2e3ea", "claude": "#c95f3d", "ollama": "#2d7fd6",
                "ok": "#2f9e64", "warn": "#c19318", "err": "#cc4444"},
    "azul":    {"bg": "#0d1b2a", "panel": "#152638", "fg": "#dce8f5", "dim": "#7c93aa",
                "bar_bg": "#1f344a", "claude": "#ffb86c", "ollama": "#5ec8ff",
                "ok": "#57c98a", "warn": "#e6c455", "err": "#ef6b6b"},
    "verde":   {"bg": "#101a12", "panel": "#182619", "fg": "#e2f0e4", "dim": "#84a08a",
                "bar_bg": "#233527", "claude": "#f0a35e", "ollama": "#6fd08c",
                "ok": "#6fd08c", "warn": "#e6c455", "err": "#ef6b6b"},
    "morado":  {"bg": "#171223", "panel": "#211a33", "fg": "#ece6f7", "dim": "#9a8fb8",
                "bar_bg": "#2f2547", "claude": "#ff9e64", "ollama": "#bb86fc",
                "ok": "#5fd39a", "warn": "#e6c455", "err": "#ef6b6b"},
}


def load() -> dict:
    cfg = dict(DEFAULTS)
    try:
        with open(CONFIG_FILE, encoding="utf-8") as f:
            cfg.update(json.load(f))
    except (OSError, ValueError):
        pass
    if cfg["theme"] not in THEMES:
        cfg["theme"] = "oscuro"
    return cfg


def save(cfg: dict) -> None:
    try:
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2, ensure_ascii=False)
    except OSError:
        pass
