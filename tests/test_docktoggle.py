"""Testes do alternador de dock com saídas simuladas de wmctrl/xprop/xwininfo.

Cenário: dois monitores lado a lado, 1920x1080 cada (tela virtual 3840x1080).
O dock fica no monitor da esquerda e reserva 90 px embaixo.
"""
from gildeskkit.core import docktoggle as dt


class FakeX:
    def __init__(self, strut=True, windows=None):
        self.calls = []
        self.strut = strut
        self.windows = windows or {}

    def __call__(self, argv):
        self.calls.append(argv)
        cmd = argv[0]
        if argv[:2] == ["xwininfo", "-root"] and "-tree" in argv:
            return ('  0x1e00003 "cairo-dock": ("cairo-dock" "Cairo-dock")  1600x120+160+960  +160+960\n'
                    '  0x2200001 "Dolphin": ("dolphin" "dolphin")  1900x1000+10+40  +10+40\n')
        if argv[:2] == ["xwininfo", "-root"]:
            return "  Width: 3840\n  Height: 1080\n"
        if cmd == "xprop" and argv[-1] == "_NET_WM_STRUT_PARTIAL":
            if argv[2] == "0x1e00003" and self.strut:
                return "_NET_WM_STRUT_PARTIAL(CARDINAL) = 0, 0, 0, 90, 0, 0, 0, 0, 0, 0, 160, 1759\n"
            return "_NET_WM_STRUT_PARTIAL:  not found.\n"
        if cmd == "wmctrl" and argv[1] == "-lG":
            return "".join(f"{wid} {d} {x} {y} {w} {h} host t\n"
                           for wid, (d, x, y, w, h, _t, _s) in self.windows.items())
        if cmd == "xprop" and argv[-1] == "_NET_WM_WINDOW_TYPE":
            return f"_NET_WM_WINDOW_TYPE(ATOM) = {self.windows[argv[2]][5]}\n"
        if cmd == "xprop" and argv[-1] == "_NET_WM_STATE":
            return f"_NET_WM_STATE(ATOM) = {self.windows[argv[2]][6]}\n"
        return ""

    def actions(self):
        return [c for c in self.calls if c[0] == "wmctrl" and c[1] == "-i"]


NORMAL = "_NET_WM_WINDOW_TYPE_NORMAL"
MAX = "_NET_WM_STATE_MAXIMIZED_VERT, _NET_WM_STATE_MAXIMIZED_HORZ"


def test_parse_strut():
    s = dt.X11.parse_strut("X = 0, 0, 0, 90, 0, 0, 0, 0, 0, 0, 160, 1759")
    assert (s.bottom, s.start_x, s.end_x) == (90, 160, 1759)
    assert dt.X11.parse_strut("X = 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0") is None
    assert dt.X11.parse_strut("not found.") is None


def test_visibility_rewrite_keeps_alpha_line():
    text = "[Accessibility]\nvisibility=4\n[TaskBar]\nvisibility alpha=0.35\n"
    out = dt.write_visibility(text, dt.FIXED)
    assert "visibility=1" in out and "visibility alpha=0.35" in out
    assert dt.read_visibility(out) == "1"
    assert dt.read_visibility(dt.write_visibility("[Position]\n", "5")) == "5"


def test_fixed_mode_only_touches_dock_monitor():
    fx = FakeX(windows={
        # maximizada no monitor do dock -> remaximiza
        "0xa": (0, 0, 0, 1920, 1080, NORMAL, MAX),
        # comum que invade o dock no monitor do dock -> encurta
        "0xb": (0, 100, 200, 800, 870, NORMAL, ""),
        # maximizada no OUTRO monitor -> não mexe
        "0xc": (0, 1920, 0, 1920, 1080, NORMAL, MAX),
        # minimizada -> não mexe
        "0xd": (0, 0, 0, 1920, 1080, NORMAL, "_NET_WM_STATE_HIDDEN, " + MAX),
        # janela do próprio dock (sticky) -> não mexe
        "0xe": (-1, 160, 960, 1600, 120, "_NET_WM_WINDOW_TYPE_DOCK", ""),
        # comum que já cabe -> não mexe
        "0xf": (0, 300, 100, 600, 500, NORMAL, ""),
    })
    x = dt.X11(fx)
    stats = dt.adjust_windows(x, dt.FIXED, x.dock_strut())
    assert stats == {"remaximizadas": 1, "encurtadas": 1}
    acts = fx.actions()
    touched = {a[3] for a in acts}
    assert touched == {"0xa", "0xb"}
    # limite = 1080 - 90 = 990; altura nova = 990 - 200 - GAP
    assert ["wmctrl", "-i", "-r", "0xb", "-e", f"0,-1,-1,-1,{990 - 200 - dt.GAP}"] in acts


def test_hidden_mode_remaximizes_but_never_shrinks():
    fx = FakeX(strut=False, windows={
        "0xa": (0, 0, 0, 1920, 990, NORMAL, MAX),
        "0xb": (0, 100, 200, 800, 870, NORMAL, ""),
    })
    x = dt.X11(fx)
    stats = dt.adjust_windows(x, dt.HIDDEN, x.dock_strut())
    assert stats == {"remaximizadas": 1, "encurtadas": 0}


def test_feature_registers_shortcut(ctx, monkeypatch):
    import gildeskkit.core.feature as feat_mod
    from gildeskkit.core.registry import by_id, load_features
    monkeypatch.setattr(feat_mod, "has_command", lambda c: True)
    # atalho antigo do usuário com a mesma tecla
    path = "/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/alternar-dock/"
    s = ctx.backend.settings("org.gnome.settings-daemon.plugins.media-keys.custom-keybinding", path)
    s.set_string("command", "/home/gil/.local/bin/alternar-dock.sh")
    s.set_string("binding", "<Super><Shift>d")
    ctx.backend.set_strv("org.gnome.settings-daemon.plugins.media-keys", "custom-keybindings", [path])

    f = by_id(load_features(ctx))["dock-toggle"]
    f.enable()
    assert f.is_enabled()
    kb = ctx.keys.get("dock-toggle")
    assert "docktoggle.py" in kb.command and kb.binding == "<Super><Shift>d"
    assert s.get_string("binding") == ""          # tecla liberada (guardada)
    f.disable()
    assert s.get_string("binding") == "<Super><Shift>d"  # devolvida


def test_window_without_type_counts_as_normal():
    fx = FakeX(windows={"0xa": (0, 0, 0, 1920, 1080, NORMAL, MAX)})
    orig = fx.__call__

    def run(argv):
        if argv[0] == "xprop" and argv[-1] == "_NET_WM_WINDOW_TYPE":
            return "_NET_WM_WINDOW_TYPE:  not found.\n"
        return orig(argv)

    x = dt.X11(run)
    assert dt.adjust_windows(x, dt.FIXED, x.dock_strut())["remaximizadas"] == 1
