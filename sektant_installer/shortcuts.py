"""Создание интернет-ярлыка GGsel на рабочем столе."""
from pathlib import Path
import os

GGSEL_URL = "https://gglead.org/ggsel3/?flow=23966"

def create_ggsel_shortcut():
    desktop = Path(os.environ.get("USERPROFILE", str(Path.home()))) / "Desktop"
    if not desktop.exists():
        desktop = Path.home() / "Desktop"
    desktop.mkdir(parents=True, exist_ok=True)
    shortcut = desktop / "GGsel.url"
    shortcut.write_text(
        "[InternetShortcut]\n"
        f"URL={GGSEL_URL}\n"
        "IconFile=https://ggsel.org/favicon.ico\n"
        "IconIndex=0\n",
        encoding="utf-8",
    )
    return shortcut
