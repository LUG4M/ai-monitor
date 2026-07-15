"""Punto de entrada: `python -m monitor` o el .exe compilado."""

from .ui import MonitorApp


def main() -> None:
    MonitorApp().run()


if __name__ == "__main__":
    main()
