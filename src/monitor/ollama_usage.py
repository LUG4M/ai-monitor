"""Consulta del estado de Ollama (IAs locales) por su API HTTP.

Usa solo la librería estándar (urllib) para no añadir dependencias.
"""

import json
import urllib.request

TIMEOUT = 2  # segundos; si Ollama no responde, se marca como apagado


def _get(url: str) -> dict | None:
    try:
        with urllib.request.urlopen(url, timeout=TIMEOUT) as r:
            return json.loads(r.read())
    except Exception:
        return None


def stats(base_url: str) -> dict:
    """Devuelve estado, modelos instalados y modelos cargados en memoria."""
    ps = _get(f"{base_url}/api/ps")
    if ps is None:
        return {"online": False, "loaded": [], "installed": []}

    loaded = []
    for m in ps.get("models", []):
        size = m.get("size", 0)
        vram = m.get("size_vram", 0)
        loaded.append({
            "name": m.get("name", "?"),
            "size": size,
            "vram": vram,
            "ram": max(size - vram, 0),  # lo que no cabe en GPU va a RAM
        })

    tags = _get(f"{base_url}/api/tags") or {}
    installed = [m.get("name", "?") for m in tags.get("models", [])]

    return {"online": True, "loaded": loaded, "installed": installed}


def fmt_bytes(n: float) -> str:
    if n >= 1024 ** 3:
        return f"{n / 1024 ** 3:.1f} GB"
    return f"{n / 1024 ** 2:.0f} MB"
