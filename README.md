# AI Monitor

Widget de escritorio para Windows, pequeño y semitransparente, que muestra en
tiempo real:

- **Claude Code (plan Pro)**: tokens consumidos en la sesión de 5 horas
  actual, en la semana y en el día, con barras de porcentaje. Los datos se
  leen de los registros locales de Claude Code (`~/.claude/projects/`), sin
  llamadas a internet.
- **Ollama (IA local)**: estado del servidor, modelos instalados
  (llama3.2:3b, qwen3:4b, …) y cuánta VRAM/RAM ocupa cada modelo cargado.

Sin dependencias: solo la librería estándar de Python. En reposo consume
menos de ~20 MB de RAM y CPU casi nula (lectura incremental de los registros).

## Uso

```
python run.py
```

- **Arrastrar** con el botón izquierdo para mover el recuadro.
- **Clic derecho** para personalizar: color (5 temas), opacidad, tamaño,
  siempre visible.
- **✕** cierra la aplicación por completo (no queda en segundo plano).

La configuración se guarda en `%APPDATA%\ai-monitor\config.json`. Ahí puedes
ajustar además `gpu_total_gb` (VRAM de tu GPU), `ollama_url` y fijar límites
manuales de tokens (`session_limit_tokens`, `weekly_limit_tokens`).

## Sobre los porcentajes de Claude

Anthropic no publica los límites exactos del plan Pro, así que el 100 % de la
barra se **autocalibra**: corresponde al bloque de 5 h (o la semana) con más
uso que hayas registrado. Si conoces tu límite real, fíjalo en el
`config.json` y la barra lo usará.

## Compilar el .exe

```
build.bat
```

Genera `dist\AIMonitor.exe` (un solo archivo, sin consola). Requiere
`pyinstaller` (se instala solo desde `requirements-dev.txt`).

## Estructura

```
monitor1/
├── run.py                  # lanzador
├── build.bat               # compilación del .exe
├── src/monitor/
│   ├── __main__.py         # punto de entrada
│   ├── config.py           # temas y configuración persistente
│   ├── claude_usage.py     # lectura de tokens de Claude Code
│   ├── ollama_usage.py     # API de Ollama
│   └── ui.py               # widget tkinter
└── README.md
```
