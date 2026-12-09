"""Organizador de janelas por zonas (como o FancyZones do Windows).

Quem faz o trabalho de verdade é a extensão **Zorin Tiling Shell**, que já vem
no Zorin OS (nada é baixado). O kit só liga a extensão, entrega layouts prontos
e guarda as escolhas. Este arquivo sabe montar os layouts no formato dela.

Formato de um layout: {"id": "Colunas", "tiles": [{"x","y","width","height","groups"}]}
com x, y, width e height de 0 a 1 (fração da tela). "groups" liga as zonas que
dividem a mesma borda: arrastar a borda redimensiona as duas juntas.
"""
from __future__ import annotations

import json
import re
from typing import Optional

UUID = "zorin-tiling-shell@zorinos.com"
SCHEMA = "org.gnome.shell.extensions.zorin-tiling-shell"
EDITOR_BUS = ("org.gnome.Shell", "/org/gnome/Shell/Extensions/ZorinTilingShell",
              "org.gnome.Shell.Extensions.ZorinTilingShell.openLayoutEditor")

# Tecla segurada ao arrastar a janela (valores da extensão)
ACTIVATION_KEYS = {"Ctrl": 0, "Alt": 1, "Super": 2, "Botão direito do mouse": 3}


def _r(v: float) -> float:
    return round(v + 0.0, 4)


def _tile(x, y, w, h) -> dict:
    return {"x": _r(x), "y": _r(y), "width": _r(w), "height": _r(h)}


def _touch(a: float, b: float) -> bool:
    return abs(a - b) < 0.002


def _overlap(a0: float, a1: float, b0: float, b1: float) -> bool:
    return min(a1, b1) - max(a0, b0) > 0.002


def assign_groups(tiles: list[dict]) -> list[dict]:
    """Calcula os grupos: um por trecho de borda dividido por zonas vizinhas."""
    n = len(tiles)
    members: list[set[int]] = []
    for vertical in (True, False):
        pos, size, ps, sz = ("x", "width", "y", "height") if vertical else ("y", "height", "x", "width")
        lines = sorted({_r(t[pos] + t[size]) for t in tiles} | {_r(t[pos]) for t in tiles})
        for line in lines:
            before = [i for i, t in enumerate(tiles) if _touch(t[pos] + t[size], line)]
            after = [i for i, t in enumerate(tiles) if _touch(t[pos], line)]
            if not before or not after:
                continue
            ids = before + after
            parent = {i: i for i in ids}

            def find(i):
                while parent[i] != i:
                    parent[i] = parent[parent[i]]
                    i = parent[i]
                return i

            for i in before:
                for j in after:
                    if _overlap(tiles[i][ps], tiles[i][ps] + tiles[i][sz],
                                tiles[j][ps], tiles[j][ps] + tiles[j][sz]):
                        parent[find(i)] = find(j)
            if vertical:
                # Bordas verticais contínuas contam como uma só (arrastar move a coluna inteira),
                # igual aos layouts que vêm com a extensão.
                for side in (before, after):
                    for i in side:
                        for j in side:
                            if _overlap(tiles[i][ps] - 0.002, tiles[i][ps] + tiles[i][sz] + 0.002,
                                        tiles[j][ps], tiles[j][ps] + tiles[j][sz]):
                                parent[find(i)] = find(j)
            comps: dict[int, set[int]] = {}
            for i in ids:
                comps.setdefault(find(i), set()).add(i)
            members.extend(c for c in comps.values() if len(c) > 1)
    out = []
    for i in range(n):
        t = dict(tiles[i])
        t["groups"] = [g + 1 for g, m in enumerate(members) if i in m]
        out.append(t)
    return out


def make_layout(name: str, tiles: list[dict]) -> dict:
    return {"id": name, "tiles": assign_groups(tiles)}


# ---------------- layouts prontos ----------------
def columns(n: int = 3, name: Optional[str] = None) -> dict:
    w = 1 / n
    return make_layout(name or ("Colunas" if n == 3 else f"{n} colunas"),
                       [_tile(i * w, 0, w, 1) for i in range(n)])


def rows(n: int = 3, name: Optional[str] = None) -> dict:
    h = 1 / n
    return make_layout(name or ("Linhas" if n == 3 else f"{n} linhas"),
                       [_tile(0, i * h, 1, h) for i in range(n)])


def grid(cols: int = 3, nrows: int = 2, name: str = "Grade") -> dict:
    w, h = 1 / cols, 1 / nrows
    return make_layout(name, [_tile(c * w, r * h, w, h) for r in range(nrows) for c in range(cols)])


def priority_grid() -> dict:
    """Uma zona grande no meio e duas colunas estreitas nas laterais."""
    return make_layout("Grade com prioridade",
                       [_tile(0, 0, 0.22, 1), _tile(0.22, 0, 0.56, 1), _tile(0.78, 0, 0.22, 1)])


def focus() -> dict:
    """Janela principal grande à esquerda e duas de apoio empilhadas à direita."""
    return make_layout("Foco", [_tile(0, 0, 0.62, 1), _tile(0.62, 0, 0.38, 0.5),
                                _tile(0.62, 0.5, 0.38, 0.5)])


def halves() -> dict:
    return columns(2, "Metades")


def presets() -> list[dict]:
    return [halves(), columns(3), rows(3), grid(3, 2), grid(2, 2, "Quatro cantos"),
            priority_grid(), focus()]


PRESET_IDS = [p["id"] for p in presets()]


def parse_spec(name: str, spec: str) -> dict:
    """Monta um layout a partir de um texto simples.

    "30,70/100" = primeira linha com duas zonas (30% e 70% da largura) e a segunda
    com uma zona inteira. Linhas separadas por "/", zonas por ",". Uma linha pode
    começar com a altura: "40:30,70/60:100" (as alturas somam 100).
    """
    name = (name or "").strip()
    if not name:
        raise ValueError("Dê um nome ao layout.")
    lines = [s.strip() for s in spec.split("/") if s.strip()]
    if not lines or len(lines) > 8:
        raise ValueError("Use de 1 a 8 linhas, separadas por “/”. Exemplo: 30,70/100")
    parsed: list[tuple[Optional[float], list[float]]] = []
    for line in lines:
        height = None
        if ":" in line:
            h, line = line.split(":", 1)
            height = float(h)
        try:
            widths = [float(x) for x in re.split(r"[,\s]+", line.strip()) if x]
        except ValueError:
            raise ValueError(f"Não entendi “{line}”. Use números, como 30,70.") from None
        if not widths or len(widths) > 8 or any(w <= 0 for w in widths):
            raise ValueError("Cada linha precisa de 1 a 8 zonas com tamanho maior que zero.")
        parsed.append((height, widths))
    fixed = [h for h, _ in parsed if h is not None]
    free = len(parsed) - len(fixed)
    rest = max(100.0 - sum(fixed), 0.0)
    heights = [h if h is not None else (rest / free if free else 0) for h, _ in parsed]
    if any(h <= 0 for h in heights) or (not free and abs(sum(fixed) - 100) > 0.5):
        raise ValueError("As alturas das linhas não fecham 100.")
    ht = sum(heights)
    tiles, y = [], 0.0
    for (_, widths), h in zip(parsed, heights):
        wt, x = sum(widths), 0.0
        for w in widths:
            tiles.append(_tile(x / wt, y / ht, w / wt, h / ht))
            x += w
        y += h
    return make_layout(name, tiles)


# ---------------- leitura e escrita da lista de layouts ----------------
def load_layouts(text: str) -> list[dict]:
    try:
        data = json.loads(text)
    except (ValueError, TypeError):
        return []
    return [l for l in data if isinstance(l, dict) and l.get("id") and l.get("tiles")]


def merge_layouts(current: list[dict], wanted: list[dict]) -> tuple[list[dict], bool]:
    """Acrescenta os layouts que faltam. Nunca troca nem apaga os do usuário."""
    have = {l["id"] for l in current}
    extra = [l for l in wanted if l["id"] not in have]
    return current + extra, bool(extra)


def dump_layouts(layouts: list[dict]) -> str:
    return json.dumps(layouts, separators=(",", ":"), ensure_ascii=False)


def selected_matrix(chosen: str, existing: list[list[str]], monitors: int, workspaces: int) -> list[list[str]]:
    """Todos os monitores e áreas de trabalho passam a usar `chosen`.

    A extensão guarda uma lista por monitor, com um layout por área de trabalho.
    """
    n_mon = max(len(existing), monitors, 1)
    n_ws = max([len(m) for m in existing] + [workspaces, 1])
    return [[chosen] * n_ws for _ in range(n_mon)]
