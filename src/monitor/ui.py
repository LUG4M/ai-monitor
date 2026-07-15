"""Widget de escritorio: recuadro pequeño, semitransparente y arrastrable.

Clic derecho abre el menú de personalización (tema, opacidad, tamaño,
siempre visible). El botón ✕ cierra el proceso por completo.
"""

import threading
import time
import tkinter as tk
import tkinter.font as tkfont

from . import config
from .claude_usage import ClaudeUsage, fmt_tokens
from . import ollama_usage

OPACITIES = [1.0, 0.9, 0.85, 0.75, 0.6, 0.45]
SCALES = {"Pequeño": 0.85, "Mediano": 1.0, "Grande": 1.2}


class Bar:
    """Barra de progreso dibujada en un Canvas (más ligera que ttk)."""

    def __init__(self, parent, colors, width, height=8):
        self.canvas = tk.Canvas(parent, width=width, height=height,
                                highlightthickness=0, bg=colors["panel"])
        self.width, self.height = width, height
        self.colors = colors
        self._bg = self.canvas.create_rectangle(0, 0, width, height,
                                                fill=colors["bar_bg"], width=0)
        self._fill = self.canvas.create_rectangle(0, 0, 0, height,
                                                  fill=colors["claude"], width=0)

    def set(self, fraction: float, color: str) -> None:
        fraction = max(0.0, min(1.0, fraction))
        self.canvas.itemconfigure(self._fill, fill=color)
        self.canvas.coords(self._fill, 0, 0, int(self.width * fraction),
                           self.height)


class MonitorApp:
    def __init__(self) -> None:
        self.cfg = config.load()
        self.claude = ClaudeUsage()
        self._claude_stats: dict = {}
        self._ollama_stats: dict = {"online": False, "loaded": [],
                                    "installed": []}
        self._lock = threading.Lock()
        self._closing = False

        self.root = tk.Tk()
        self.root.withdraw()  # se muestra al terminar de construir
        self._build_window()
        self._start_pollers()
        self.root.deiconify()

    # ---- ventana ---------------------------------------------------------

    def _build_window(self) -> None:
        r = self.root
        r.title("AI Monitor")
        r.overrideredirect(True)  # sin bordes ni barra de título
        r.attributes("-alpha", self.cfg["opacity"])
        r.attributes("-topmost", self.cfg["always_on_top"])

        s = self.cfg["scale"]
        self.colors = config.THEMES[self.cfg["theme"]]
        self.f_title = tkfont.Font(family="Segoe UI", size=int(10 * s),
                                   weight="bold")
        self.f_small = tkfont.Font(family="Segoe UI", size=int(8 * s))
        self.f_tiny = tkfont.Font(family="Segoe UI", size=int(7 * s))
        self.bar_w = int(215 * s)
        pad = int(10 * s)

        c = self.colors
        r.configure(bg=c["bg"])
        self.frame = tk.Frame(r, bg=c["panel"], padx=pad, pady=pad,
                              highlightbackground=c["bar_bg"],
                              highlightthickness=1)
        self.frame.pack(fill="both", expand=True, padx=2, pady=2)

        # cabecera con título y botón de cierre
        head = tk.Frame(self.frame, bg=c["panel"])
        head.pack(fill="x")
        tk.Label(head, text="AI Monitor", font=self.f_title, bg=c["panel"],
                 fg=c["fg"]).pack(side="left")
        close = tk.Label(head, text="✕", font=self.f_title, bg=c["panel"],
                         fg=c["dim"], cursor="hand2")
        close.pack(side="right")
        close.bind("<Button-1>", lambda e: self.close())
        close.bind("<Enter>", lambda e: close.configure(fg=c["err"]))
        close.bind("<Leave>", lambda e: close.configure(fg=c["dim"]))

        # ---- sección Claude
        self._section("CLAUDE (plan Pro)")
        self.lbl_session = self._row_label()
        self.bar_session = Bar(self.frame, c, self.bar_w)
        self.bar_session.canvas.pack(anchor="w", pady=(1, 0))
        self.sub_session = self._row_label(dim=True, tiny=True)
        self.lbl_week = self._row_label()
        self.bar_week = Bar(self.frame, c, self.bar_w)
        self.bar_week.canvas.pack(anchor="w", pady=(1, 0))
        self.sub_week = self._row_label(dim=True, tiny=True)
        self.lbl_today = self._row_label(dim=True)

        # ---- modelos más usados (según registros de Claude Code)
        self._section("MODELOS MÁS USADOS")
        self.model_rows: list[tuple[tk.Label, Bar]] = []
        self.model_box = tk.Frame(self.frame, bg=c["panel"])
        self.model_box.pack(fill="x")

        # ---- sección Ollama
        self._section("OLLAMA (IA local)")
        self.lbl_ollama = self._row_label()
        self.ollama_rows: list[tuple[tk.Label, Bar]] = []
        self.ollama_box = tk.Frame(self.frame, bg=c["panel"])
        self.ollama_box.pack(fill="x")

        # mover la ventana arrastrando
        for w in (self.frame, head):
            w.bind("<Button-1>", self._drag_start)
            w.bind("<B1-Motion>", self._drag_move)
        r.bind("<Button-3>", self._menu)

        pos = self.cfg.get("position")
        if pos:
            r.geometry(f"+{pos[0]}+{pos[1]}")
        else:
            r.update_idletasks()
            x = r.winfo_screenwidth() - r.winfo_reqwidth() - 30
            r.geometry(f"+{x}+40")

    def _section(self, text: str) -> None:
        tk.Label(self.frame, text=text, font=self.f_tiny, bg=self.colors["panel"],
                 fg=self.colors["dim"]).pack(anchor="w", pady=(6, 1))

    def _row_label(self, dim: bool = False, tiny: bool = False) -> tk.Label:
        lbl = tk.Label(self.frame, text="…",
                       font=self.f_tiny if tiny else self.f_small,
                       bg=self.colors["panel"],
                       fg=self.colors["dim"] if dim else self.colors["fg"])
        lbl.pack(anchor="w", pady=(0, 3) if tiny else 0)
        return lbl

    # ---- arrastre y menú ---------------------------------------------------

    def _drag_start(self, e) -> None:
        self._dx, self._dy = e.x_root - self.root.winfo_x(), \
            e.y_root - self.root.winfo_y()

    def _drag_move(self, e) -> None:
        x, y = e.x_root - self._dx, e.y_root - self._dy
        self.root.geometry(f"+{x}+{y}")
        self.cfg["position"] = [x, y]

    def _menu(self, e) -> None:
        c = self.colors
        m = tk.Menu(self.root, tearoff=0, bg=c["panel"], fg=c["fg"],
                    activebackground=c["bar_bg"], activeforeground=c["fg"])

        themes = tk.Menu(m, tearoff=0, bg=c["panel"], fg=c["fg"])
        for name in config.THEMES:
            themes.add_radiobutton(label=name.capitalize(),
                                   command=lambda n=name: self._set("theme", n))
        m.add_cascade(label="Color", menu=themes)

        bars = tk.Menu(m, tearoff=0, bg=c["panel"], fg=c["fg"])
        bars.add_radiobutton(label="Según tema",
                             command=lambda: self._set("bar_color", None))
        for name, hexcolor in config.BAR_COLORS.items():
            bars.add_radiobutton(
                label=name, foreground=hexcolor,
                command=lambda h=hexcolor: self._set("bar_color", h))
        m.add_cascade(label="Color de barras", menu=bars)

        opac = tk.Menu(m, tearoff=0, bg=c["panel"], fg=c["fg"])
        for a in OPACITIES:
            opac.add_radiobutton(label=f"{int(a * 100)}%",
                                 command=lambda a=a: self._set("opacity", a))
        m.add_cascade(label="Opacidad", menu=opac)

        sizes = tk.Menu(m, tearoff=0, bg=c["panel"], fg=c["fg"])
        for label, s in SCALES.items():
            sizes.add_radiobutton(label=label,
                                  command=lambda s=s: self._set("scale", s))
        m.add_cascade(label="Tamaño", menu=sizes)

        m.add_checkbutton(label="Siempre visible",
                          onvalue=True, offvalue=False,
                          variable=tk.BooleanVar(value=self.cfg["always_on_top"]),
                          command=lambda: self._set(
                              "always_on_top", not self.cfg["always_on_top"]))
        m.add_separator()
        m.add_command(label="Cerrar", command=self.close)
        m.tk_popup(e.x_root, e.y_root)

    def _set(self, key: str, value) -> None:
        self.cfg[key] = value
        config.save(self.cfg)
        if key == "opacity":
            self.root.attributes("-alpha", value)
        elif key == "always_on_top":
            self.root.attributes("-topmost", value)
        elif key == "bar_color":
            self._paint()  # las barras toman el color en el siguiente pintado
        else:  # tema o tamaño: reconstruir la ventana
            for w in self.root.winfo_children():
                w.destroy()
            self._build_window()
            self._paint()

    # ---- sondeos en segundo plano -----------------------------------------

    def _start_pollers(self) -> None:
        threading.Thread(target=self._poll_claude, daemon=True).start()
        threading.Thread(target=self._poll_ollama, daemon=True).start()
        self.root.after(500, self._tick)

    def _poll_claude(self) -> None:
        while not self._closing:
            self.claude.refresh()
            with self._lock:
                self._claude_stats = self.claude.stats()
            time.sleep(self.cfg["claude_poll_s"])

    def _poll_ollama(self) -> None:
        while not self._closing:
            st = ollama_usage.stats(self.cfg["ollama_url"])
            with self._lock:
                self._ollama_stats = st
            time.sleep(self.cfg["ollama_poll_s"])

    def _tick(self) -> None:
        if self._closing:
            return
        self._paint()
        self.root.after(1000, self._tick)

    # ---- pintado ------------------------------------------------------------

    @staticmethod
    def _level_color(c: dict, frac: float) -> str:
        return c["err"] if frac > 0.9 else c["warn"] if frac > 0.7 else None

    def _bar_color(self, kind: str) -> str:
        return self.cfg["bar_color"] or self.colors[kind]

    def _paint(self) -> None:
        with self._lock:
            cs, os_ = dict(self._claude_stats), dict(self._ollama_stats)
        c = self.colors
        if cs:
            limit = self.cfg["session_limit_tokens"] or cs["max_block"] or 1
            used = cs["session_tokens"]
            frac = used / limit
            rest = ""
            if cs["session_ends"]:
                mins = max(0, int((cs["session_ends"] - time.time()) // 60))
                rest = f" · quedan {mins // 60}h{mins % 60:02d}m"
            self.lbl_session.configure(text=f"Sesión 5h ({frac:.0%}){rest}")
            self.bar_session.set(
                frac, self._level_color(c, frac) or self._bar_color("claude"))
            self.sub_session.configure(
                text=f"{fmt_tokens(used)} usados · faltan "
                     f"{fmt_tokens(max(0, limit - used))} de {fmt_tokens(limit)}")

            wlimit = self.cfg["weekly_limit_tokens"] or cs["max_week"] or 1
            wused = cs["week_tokens"]
            wfrac = wused / wlimit
            self.lbl_week.configure(text=f"Semana ({wfrac:.0%})")
            self.bar_week.set(
                wfrac, self._level_color(c, wfrac) or self._bar_color("claude"))
            self.sub_week.configure(
                text=f"{fmt_tokens(wused)} usados · faltan "
                     f"{fmt_tokens(max(0, wlimit - wused))} de {fmt_tokens(wlimit)}")

            self.lbl_today.configure(
                text=f"Hoy: {fmt_tokens(cs['today_tokens'])} tokens"
                     f" · total: {fmt_tokens(cs['total_tokens'])}")

            total_models = sum(t for _, t in cs["models"]) or 1
            self._sync_rows(
                self.model_box, self.model_rows,
                [(f"{name} · {fmt_tokens(tokens)} ({tokens / total_models:.0%})",
                  tokens / total_models, self._bar_color("claude"))
                 for name, tokens in cs["models"]])

        # Ollama
        if not os_["online"]:
            self.lbl_ollama.configure(text="● Apagado", fg=c["dim"])
            self._sync_rows(self.ollama_box, self.ollama_rows, [])
            return
        n = len(os_["installed"])
        loaded = os_["loaded"]
        if loaded:
            self.lbl_ollama.configure(
                text=f"● Activo · {len(loaded)} en memoria · {n} instalados",
                fg=c["ok"])
        else:
            self.lbl_ollama.configure(
                text=f"● En espera · {n} modelos instalados", fg=c["ok"])
        gpu_total = self.cfg["gpu_total_gb"] * 1024 ** 3
        rows = []
        for m in loaded:
            frac = m["vram"] / gpu_total if gpu_total else 0
            extra = (f" (+{ollama_usage.fmt_bytes(m['ram'])} RAM)"
                     if m["ram"] > 50 * 1024 ** 2 else "")
            libre = max(0.0, gpu_total - m["vram"])
            rows.append((f"{m['name']} · usa "
                         f"{ollama_usage.fmt_bytes(m['vram'])}"
                         f" · libre {ollama_usage.fmt_bytes(libre)}"
                         f" ({frac:.0%}){extra}",
                         frac,
                         self._level_color(c, frac) or self._bar_color("ollama")))
        self._sync_rows(self.ollama_box, self.ollama_rows, rows)

    def _sync_rows(self, box: tk.Frame,
                   store: list[tuple[tk.Label, Bar]],
                   rows: list[tuple[str, float, str]]) -> None:
        """Crea/elimina filas etiqueta+barra hasta igualar `rows` y las pinta."""
        c = self.colors
        while len(store) < len(rows):
            lbl = tk.Label(box, text="", font=self.f_small,
                           bg=c["panel"], fg=c["fg"])
            lbl.pack(anchor="w")
            bar = Bar(box, c, self.bar_w)
            bar.canvas.pack(anchor="w", pady=(1, 4))
            store.append((lbl, bar))
        while len(store) > len(rows):
            lbl, bar = store.pop()
            lbl.destroy()
            bar.canvas.destroy()
        for (lbl, bar), (text, frac, color) in zip(store, rows):
            lbl.configure(text=text)
            bar.set(frac, color)

    # ---- ciclo de vida -------------------------------------------------------

    def close(self) -> None:
        self._closing = True
        config.save(self.cfg)
        self.root.destroy()

    def run(self) -> None:
        try:
            self.root.mainloop()
        finally:
            self._closing = True
