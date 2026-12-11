"""Os três níveis de "voltar atrás".

1. turn_off_all      → desliga cada função do kit, devolvendo os valores que
                        existiam antes de ela ser ligada.
2. restore_snapshot  → volta ao ponto salvo (o instalador cria um antes de mexer).
3. factory_reset     → padrão de fábrica da distribuição (ex.: Zorin original).
"""
from __future__ import annotations

import json
import time
from pathlib import Path

from gildeskkit.core import cairodock as cd
from gildeskkit.core import filepicker as fp
from gildeskkit.core import paths
from gildeskkit.core.backend import Key
from gildeskkit.core.feature import Context, Feature
from gildeskkit.core.keybindings import PREFIX

SNAPSHOT_DIRS = [
    "/org/gnome/desktop/interface/",
    "/org/gnome/desktop/wm/",
    "/org/gnome/desktop/notifications/",
    "/org/gnome/desktop/peripherals/touchpad/",
    "/org/gnome/mutter/",
    "/org/gnome/shell/",
    "/org/gnome/settings-daemon/plugins/media-keys/",
    "/org/gnome/settings-daemon/plugins/color/",
]

FACTORY_KEYS = [
    Key("org.gnome.desktop.interface", k) for k in (
        "gtk-theme", "icon-theme", "cursor-theme", "color-scheme", "cursor-size",
        "text-scaling-factor", "enable-animations", "enable-hot-corners",
        "clock-show-weekday", "show-battery-percentage", "locate-pointer")
] + [
    Key("org.gnome.desktop.wm.preferences", "button-layout"),
    Key("org.gnome.shell.keybindings", "show-screenshot-ui"),
    Key("org.gnome.shell.keybindings", "screenshot"),
    Key("org.gnome.shell.keybindings", "screenshot-window"),
    Key("org.gnome.shell", "enabled-extensions"),
    Key("org.gnome.shell", "disabled-extensions"),
    Key(dconf_path="/org/gnome/shell/extensions/user-theme/name"),
]


def turn_off_all(features: list[Feature]) -> list[str]:
    notes = []
    for f in reversed(features):
        if f.kind != "toggle" or not f.part_of_reset:
            continue
        try:
            if f.availability()[0] and f.is_enabled():
                f.disable()
        except Exception as exc:
            notes.append(f"{f.title}: {exc}")
    return notes


# ---------------- ponto salvo ----------------
def take_snapshot(ctx: Context, label: str = "manual") -> Path:
    data = {"label": label, "created": time.strftime("%Y-%m-%d %H:%M:%S"), "dconf": {}, "files": {}}
    if ctx.backend.dconf_available():
        for d in SNAPSHOT_DIRS:
            data["dconf"][d] = ctx.backend.dconf_dump(d)
    for f in (cd.autostart_file(), cd.conf_path(),
              fp.portal_conf_path(), fp.kdeglobals_path(), fp.portal_kderc_path()):
        data["files"][str(f)] = f.read_text(errors="ignore") if f.exists() else None
    out_dir = paths.snapshots_dir()
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"{time.strftime('%Y%m%d-%H%M%S')}-{label}.json"
    out.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    first = out_dir / "instalacao.json"
    if label == "instalacao" and not first.exists():
        first.write_text(out.read_text(encoding="utf-8"), encoding="utf-8")
    return out


def list_snapshots() -> list[Path]:
    d = paths.snapshots_dir()
    return sorted(d.glob("*.json"), reverse=True) if d.is_dir() else []


def install_snapshot() -> Path | None:
    p = paths.snapshots_dir() / "instalacao.json"
    return p if p.exists() else None


def restore_snapshot(ctx: Context, snapshot: Path) -> None:
    data = json.loads(snapshot.read_text(encoding="utf-8"))
    cd.stop()
    for d, content in data.get("dconf", {}).items():
        ctx.backend.dconf_load(d, content)
    for fname, text in data.get("files", {}).items():
        f = Path(fname)
        if text is None:
            if f.exists():
                f.unlink()
        else:
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(text)
    ctx.state.data = {}
    ctx.state.save()
    if cd.autostart_enabled():
        cd.start()
    portal_files = {str(fp.portal_conf_path()), str(fp.kdeglobals_path()), str(fp.portal_kderc_path())}
    if portal_files & set(data.get("files", {})):
        fp.restart_portals(include_main=True)


# ---------------- padrão de fábrica ----------------
def factory_reset(ctx: Context, features: list[Feature]) -> list[str]:
    notes = turn_off_all(features)
    cd.stop()
    if cd.autostart_file().exists():
        cd.autostart_file().unlink()
    kb = ctx.keys
    if kb.available():
        for c in kb.list():
            if c.ours:
                kb.remove(c.path.rstrip("/").rsplit("/", 1)[-1][len(PREFIX):])
    for k in FACTORY_KEYS:
        try:
            if ctx.backend.available(k):
                ctx.backend.reset(k)
        except Exception as exc:
            notes.append(f"{k.ident}: {exc}")
    ctx.state.data = {}
    ctx.state.save()
    return notes
