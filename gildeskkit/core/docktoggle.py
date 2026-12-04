#!/usr/bin/env python3
"""Alterna o Cairo-Dock entre dois modos e reajusta as janelas abertas.

  • fixo   (visibility=1): o dock fica sempre visível e reserva o espaço dele;
                            janelas param acima do dock.
  • oculto (visibility=5): o dock some e as janelas ocupam a tela toda;
                            encostar o mouse embaixo mostra o dock por cima.

Funciona com um ou mais monitores (sessão X11): o espaço reservado é lido da
própria janela do dock (_NET_WM_STRUT_PARTIAL), que diz a altura E em qual faixa
horizontal (qual monitor) o dock está. Só as janelas daquela faixa são ajustadas.

Este arquivo não depende do resto do kit, então também roda sozinho:

    python3 docktoggle.py              # alterna
    python3 docktoggle.py --fixo       # força o modo fixo
    python3 docktoggle.py --oculto     # força o modo oculto
    python3 docktoggle.py --ajustar    # só reajusta as janelas
    python3 docktoggle.py --info       # mostra o que ele enxerga (diagnóstico)

Precisa de: cairo-dock, wmctrl, xprop e xwininfo (pacotes wmctrl e x11-utils).
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

FIXED = "1"
HIDDEN = "5"
MIN_HEIGHT = 200      # nunca encolhe uma janela abaixo disso
GAP = 8               # folga entre a janela e o dock, em pixels
REQUIRED = ("cairo-dock", "wmctrl", "xprop", "xwininfo")


def conf_path() -> Path:
    base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    return base / "cairo-dock" / "current_theme" / "cairo-dock.conf"


# ------------------------------------------------------------------ comandos
Runner = Callable[[list[str]], str]


def default_run(argv: list[str]) -> str:
    if not shutil.which(argv[0]):
        return ""
    try:
        return subprocess.run(argv, capture_output=True, text=True, timeout=5).stdout
    except (subprocess.SubprocessError, OSError):
        return ""


@dataclass
class Strut:
    """Espaço reservado pelo dock na borda de baixo."""
    bottom: int     # altura reservada, medida a partir da base da tela virtual
    start_x: int    # faixa horizontal onde a reserva vale (o monitor do dock)
    end_x: int


@dataclass
class Win:
    id: str
    desktop: int
    x: int
    y: int
    w: int
    h: int


class X11:
    """Leitura e controle de janelas via wmctrl/xprop/xwininfo."""

    def __init__(self, run: Runner = default_run) -> None:
        self.run = run

    # ---- tela
    def root_size(self) -> tuple[int, int]:
        out = self.run(["xwininfo", "-root"])
        w = re.search(r"Width:\s*(\d+)", out)
        h = re.search(r"Height:\s*(\d+)", out)
        return (int(w.group(1)) if w else 0, int(h.group(1)) if h else 0)

    def monitors(self) -> list[tuple[int, int, int, int]]:
        """[(x, y, largura, altura)] de cada monitor (só para diagnóstico)."""
        out = self.run(["xrandr", "--listmonitors"])
        return [(int(m[2]), int(m[3]), int(m[0]), int(m[1]))
                for m in re.findall(r"(\d+)/\d+x(\d+)/\d+\+(-?\d+)\+(-?\d+)", out)]

    # ---- dock
    def dock_window_ids(self) -> list[str]:
        out = self.run(["xwininfo", "-root", "-tree"])
        ids = []
        for line in out.splitlines():
            if "cairo-dock" in line.lower():
                m = re.match(r"\s*(0x[0-9a-fA-F]+)", line)
                if m:
                    ids.append(m.group(1))
        return ids

    @staticmethod
    def parse_strut(text: str) -> Optional[Strut]:
        if "=" not in text:
            return None
        try:
            v = [int(x) for x in text.split("=", 1)[1].replace(" ", "").split(",")]
        except ValueError:
            return None
        if len(v) < 12 or v[3] <= 0:
            return None
        return Strut(bottom=v[3], start_x=v[10], end_x=v[11])

    def dock_strut(self) -> Optional[Strut]:
        best = None
        for wid in self.dock_window_ids():
            s = self.parse_strut(self.run(["xprop", "-id", wid, "_NET_WM_STRUT_PARTIAL"]))
            if s and (best is None or s.bottom > best.bottom):
                best = s
        return best

    # ---- janelas
    def windows(self) -> list[Win]:
        out = self.run(["wmctrl", "-lG"])
        wins = []
        for line in out.splitlines():
            p = line.split()
            if len(p) >= 6 and p[0].startswith("0x"):
                try:
                    wins.append(Win(p[0], int(p[1]), int(p[2]), int(p[3]), int(p[4]), int(p[5])))
                except ValueError:
                    continue
        return wins

    def prop(self, wid: str, name: str) -> str:
        return self.run(["xprop", "-id", wid, name])

    def remaximize(self, wid: str) -> None:
        self.run(["wmctrl", "-i", "-r", wid, "-b", "remove,maximized_vert,maximized_horz"])
        self.run(["wmctrl", "-i", "-r", wid, "-b", "add,maximized_vert,maximized_horz"])

    def set_height(self, wid: str, h: int) -> None:
        self.run(["wmctrl", "-i", "-r", wid, "-e", f"0,-1,-1,-1,{h}"])


# ------------------------------------------------------------------ ajuste
def adjust_windows(x: X11, mode: str, strut: Optional[Strut]) -> dict[str, int]:
    """Remaximiza as janelas maximizadas e, no modo fixo, encurta as que
    invadem o dock. Janelas em outros monitores não são tocadas."""
    stats = {"remaximizadas": 0, "encurtadas": 0}
    _root_w, root_h = x.root_size()
    limit = root_h - strut.bottom if (strut and root_h) else None

    def on_dock_monitor(w: Win) -> bool:
        if not strut:
            return True
        return w.x < strut.end_x and w.x + w.w > strut.start_x

    for w in x.windows():
        if w.desktop == -1:                       # dock, ícones da área de trabalho
            continue
        wtype = x.prop(w.id, "_NET_WM_WINDOW_TYPE")
        # sem tipo declarado = janela normal (regra do padrão EWMH; ex.: xterm)
        if "=" in wtype and "NORMAL" not in wtype:
            continue
        state = x.prop(w.id, "_NET_WM_STATE")
        if "HIDDEN" in state:                     # minimizada
            continue
        if not on_dock_monitor(w):
            continue
        if "MAXIMIZED_VERT" in state:
            x.remaximize(w.id)
            stats["remaximizadas"] += 1
        elif mode == FIXED and limit is not None and w.y < limit < w.y + w.h:
            x.set_height(w.id, max(MIN_HEIGHT, limit - w.y - GAP))
            stats["encurtadas"] += 1
    return stats


# ------------------------------------------------------------------ config
def read_visibility(text: str) -> Optional[str]:
    m = re.search(r"^visibility\s*=\s*(\S+)", text, re.M)
    return m.group(1) if m else None


def write_visibility(text: str, value: str) -> str:
    if read_visibility(text) is None:
        if "[Accessibility]" in text:
            return text.replace("[Accessibility]", f"[Accessibility]\nvisibility={value}", 1)
        return text + f"\n[Accessibility]\nvisibility={value}\n"
    return re.sub(r"^visibility\s*=.*$", f"visibility={value}", text, count=1, flags=re.M)


# ------------------------------------------------------------------ processo
def _running() -> bool:
    return subprocess.run(["pgrep", "-x", "cairo-dock"], capture_output=True).returncode == 0


def _stop_dock() -> None:
    subprocess.run(["pkill", "-x", "cairo-dock"], capture_output=True)
    for _ in range(40):
        if not _running():
            break
        time.sleep(0.1)


def _start_dock(opengl: bool) -> None:
    subprocess.Popen(["cairo-dock", "-o" if opengl else "-c"], stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL, start_new_session=True)


def _wait(cond: Callable[[], bool], timeout: float) -> bool:
    end = time.time() + timeout
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.15)
    return False


def notify(msg: str) -> None:
    if shutil.which("notify-send"):
        subprocess.run(["notify-send", "-i", "view-app-grid-symbolic", "Dock", msg],
                       capture_output=True)


def missing_tools() -> list[str]:
    return [c for c in REQUIRED if not shutil.which(c)]


def set_mode(mode: Optional[str] = None, opengl: bool = True, x: Optional[X11] = None) -> str:
    """Aplica o modo (FIXED/HIDDEN). Sem modo, alterna. Retorna a mensagem."""
    x = x or X11()
    conf = conf_path()
    if not conf.exists():
        raise FileNotFoundError("Configuração do Cairo-Dock não encontrada. Abra o Cairo-Dock uma vez.")
    text = conf.read_text(errors="ignore")
    current = read_visibility(text)
    if mode is None:
        mode = HIDDEN if current == FIXED else FIXED

    _stop_dock()                             # para antes de editar (o dock regrava ao sair)
    conf.write_text(write_visibility(conf.read_text(errors="ignore"), mode))
    _start_dock(opengl)

    if mode == FIXED:
        _wait(lambda: x.dock_strut() is not None, 8.0)     # espera a reserva existir
    else:
        _wait(_running, 5.0)
        _wait(lambda: x.dock_strut() is None, 3.0)
    time.sleep(0.4)                          # o GNOME recalcula a área livre
    strut = x.dock_strut()
    stats = adjust_windows(x, mode, strut)
    if mode == FIXED:
        msg = "Dock fixo: as janelas ficam acima dele"
    else:
        msg = "Dock oculto: janelas em tela cheia (encoste o mouse embaixo para ver o dock)"
    if stats["remaximizadas"] or stats["encurtadas"]:
        msg += f" · {stats['remaximizadas']} remaximizada(s), {stats['encurtadas']} encurtada(s)"
    return msg


def info(x: Optional[X11] = None) -> str:
    x = x or X11()
    lines = [f"Config: {conf_path()}"]
    if conf_path().exists():
        lines.append(f"Modo atual: visibility={read_visibility(conf_path().read_text(errors='ignore'))}"
                     " (1 = fixo, 5 = oculto)")
    lines.append(f"Tela virtual: {x.root_size()}")
    for i, m in enumerate(x.monitors()):
        lines.append(f"Monitor {i}: x={m[0]} y={m[1]} {m[2]}x{m[3]}")
    s = x.dock_strut()
    lines.append(f"Reserva do dock: {s}" if s else "Reserva do dock: nenhuma (modo oculto ou dock fechado)")
    falta = missing_tools()
    if falta:
        lines.append("Faltando: " + ", ".join(falta))
    return "\n".join(lines)


def main(argv: Optional[list[str]] = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    falta = missing_tools()
    if "--info" in args:
        print(info())
        return 0
    if falta:
        msg = "Instale antes: " + ", ".join(falta) + " (ex.: sudo apt install wmctrl x11-utils)"
        print(msg)
        notify(msg)
        return 1
    opengl = "--cairo" not in args
    try:
        if "--ajustar" in args:
            text = conf_path().read_text(errors="ignore") if conf_path().exists() else ""
            mode = read_visibility(text) or FIXED
            stats = adjust_windows(X11(), mode, X11().dock_strut())
            msg = f"Janelas ajustadas: {stats}"
        else:
            mode = FIXED if "--fixo" in args else HIDDEN if "--oculto" in args else None
            msg = set_mode(mode, opengl)
    except Exception as exc:
        msg = f"Erro: {exc}"
        print(msg)
        notify(msg)
        return 1
    print(msg)
    notify(msg)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
