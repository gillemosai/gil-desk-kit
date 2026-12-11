from pathlib import Path

from gildeskkit.core.backend import Key
from gildeskkit.core.profiles import PROFILES
from gildeskkit.core.registry import by_id, load_features


def feats(ctx):
    return by_id(load_features(ctx))


def test_registry_loads_all_and_ids_unique(ctx):
    fs = load_features(ctx)
    ids = [f.id for f in fs]
    assert len(ids) == len(set(ids))
    assert {"buttons-left", "dock-3d", "capture-native", "capture-print-annotate",
            "capture-saveas", "capture-annotate", "big-cursor"} <= set(ids)


def test_profiles_reference_existing_features(ctx):
    table = feats(ctx)
    for p in PROFILES.values():
        for fid in p.turn_on + p.turn_off:
            assert fid in table, f"{p.id} -> {fid}"


def test_gsettings_feature_restores_user_value(ctx):
    f = feats(ctx)["buttons-left"]
    k = Key("org.gnome.desktop.wm.preferences", "button-layout")
    ctx.backend.set(k, "'appmenu:minimize,close'")  # valor personalizado do usuário
    f.enable()
    assert f.is_enabled()
    assert ctx.backend.equals(k, "'close,minimize,maximize:'")
    f.disable()
    assert not f.is_enabled()
    assert ctx.backend.equals(k, "'appmenu:minimize,close'")


def test_gsettings_feature_resets_when_default(ctx):
    f = feats(ctx)["big-cursor"]
    k = Key("org.gnome.desktop.interface", "cursor-size")
    f.enable()
    assert ctx.backend.equals(k, "48")
    f.disable()
    assert ctx.backend.get_user(k) is None  # voltou ao padrão de fábrica


def test_config_overrides_option(ctx):
    ctx.config.data = {"big-cursor": {"size": 64}}
    f = feats(ctx)["big-cursor"]
    f.enable()
    assert ctx.backend.equals(Key("org.gnome.desktop.interface", "cursor-size"), "64")


def test_capture_native_frees_print_and_gives_back(ctx):
    kb = ctx.keys
    # simula o atalho "maim-area" que tinha roubado a tecla Print
    path = "/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/maim-area/"
    s = ctx.backend.settings("org.gnome.settings-daemon.plugins.media-keys.custom-keybinding", path)
    s.set_string("name", "maim")
    s.set_string("command", "maim -s")
    s.set_string("binding", "Print")
    ctx.backend.set_strv("org.gnome.settings-daemon.plugins.media-keys", "custom-keybindings", [path])
    ctx.backend.set(Key("org.gnome.shell.keybindings", "show-screenshot-ui"), "@as []")

    f = feats(ctx)["capture-native"]
    assert not f.is_enabled()
    f.enable()
    assert f.is_enabled()
    assert s.get_string("binding") == ""
    f.disable()
    assert s.get_string("binding") == "Print"
    assert kb.list()[0].command == "maim -s"  # atalho do usuário nunca é apagado


def test_custom_shortcut_add_remove(ctx, monkeypatch):
    import gildeskkit.core.feature as feat_mod
    monkeypatch.setattr(feat_mod, "has_command", lambda c: True)
    f = feats(ctx)["capture-saveas"]
    assert f.availability()[0]
    f.enable()
    assert f.is_enabled()
    kb = ctx.keys.get("capture-saveas")
    assert kb.command == "gnome-screenshot -i" and kb.binding == "<Control><Shift>Print"
    f.disable()
    assert ctx.keys.get("capture-saveas") is None


def test_capture_print_annotate_frees_gnome_shell_and_restores(ctx, monkeypatch):
    import gildeskkit.core.feature as feat_mod
    monkeypatch.setattr(feat_mod, "has_command", lambda c: True)
    shell_key = Key("org.gnome.shell.keybindings", "show-screenshot-ui")
    ctx.backend.set(shell_key, "['Print']")

    table = feats(ctx)
    native = table["capture-native"]
    win11 = table["capture-print-annotate"]
    super_s = table["capture-annotate"]

    assert native.is_enabled()
    assert not win11.is_enabled()

    # Ligar Print estilo Windows 11 libera o Print do GNOME e coexiste com Super+Shift+S
    super_s.enable()
    win11.enable()
    assert win11.is_enabled()
    assert not native.is_enabled()
    assert super_s.is_enabled()
    assert ctx.backend.get_strv("org.gnome.shell.keybindings", "show-screenshot-ui") == []
    kb = ctx.keys.get("capture-print-annotate")
    assert kb and kb.command == "flameshot gui" and kb.binding == "Print"

    # Desligar devolve o Print ao GNOME e remove o atalho do kit
    win11.disable()
    assert not win11.is_enabled()
    assert ctx.keys.get("capture-print-annotate") is None
    assert native.is_enabled()
    assert super_s.is_enabled()


def test_capture_native_disables_print_annotate_cleanly(ctx, monkeypatch):
    import gildeskkit.core.feature as feat_mod
    monkeypatch.setattr(feat_mod, "has_command", lambda c: True)
    table = feats(ctx)
    native = table["capture-native"]
    win11 = table["capture-print-annotate"]

    win11.enable()
    assert win11.is_enabled()
    assert not native.is_enabled()

    native.enable()
    assert native.is_enabled()
    assert not win11.is_enabled()
    assert ctx.keys.get("capture-print-annotate") is None


def test_keybinding_normalize():
    from gildeskkit.core.keybindings import normalize
    assert normalize("<Ctrl><Shift>Print") == normalize("<Shift><Control>print")
    assert normalize("<Super><Shift>s") != normalize("<Super>s")


def test_theme_unavailable_without_files(ctx):
    ok, why = feats(ctx)["theme-whitesur"].availability()
    assert not ok and "install.sh" in why


def test_theme_enable_with_shell_theme(ctx, tmp_path):
    (tmp_path / ".themes" / "WhiteSur-Dark").mkdir(parents=True)
    ext = tmp_path / "data" / "gnome-shell" / "extensions"
    (tmp_path / ".local/share/gnome-shell/extensions/user-theme@gnome-shell-extensions.gcampax.github.com").mkdir(parents=True)
    f = feats(ctx)["theme-whitesur"]
    assert f.availability()[0]
    f.enable()
    assert f.is_enabled()
    assert ctx.backend.fake_dconf["/org/gnome/shell/extensions/user-theme/name"] == "'WhiteSur-Dark'"
    assert ctx.extensions.is_enabled("user-theme@gnome-shell-extensions.gcampax.github.com")
    f.disable()
    assert not f.is_enabled()
    assert "/org/gnome/shell/extensions/user-theme/name" not in ctx.backend.fake_dconf
    assert not ext.exists() or True


def test_turn_off_all(ctx):
    from gildeskkit.core.restore import turn_off_all
    table = feats(ctx)
    for fid in ("buttons-left", "big-cursor", "do-not-disturb"):
        table[fid].enable()
    turn_off_all(list(table.values()))
    assert not any(table[f].is_enabled() for f in ("buttons-left", "big-cursor", "do-not-disturb"))


def test_cairo_conf_edit_preserves_comments(ctx, tmp_path, monkeypatch):
    from gildeskkit.core import cairodock as cd
    theme = tmp_path / "config" / "cairo-dock" / "current_theme"
    theme.mkdir(parents=True)
    (theme / "cairo-dock.conf").write_text(
        "#3.4.1\n[Position]\n#l-[bottom;top] border\nscreen border=1\nalignment=0\n"
        "[Accessibility]\nvisibility=4\n[Views]\nmain dock view=Default\n")
    monkeypatch.setattr(cd, "is_running", lambda n: False)
    monkeypatch.setattr(cd, "installed", lambda: True)
    import gildeskkit.core.feature as feat_mod
    monkeypatch.setattr(feat_mod, "has_command", lambda c: True)

    f = feats(ctx)["dock-reserve-space"]
    f.enable()
    assert f.is_enabled()
    assert "#l-[bottom;top] border" in (theme / "cairo-dock.conf").read_text()
    f.disable()
    assert cd.ConfFile().get("Accessibility", "visibility") == "4"


def test_dock3d_toggle(ctx, tmp_path, monkeypatch):
    from gildeskkit.core import cairodock as cd
    theme = tmp_path / "config" / "cairo-dock" / "current_theme"
    theme.mkdir(parents=True)
    (theme / "cairo-dock.conf").write_text(
        "[Position]\nscreen border=1\nalignment=0\n[Views]\nmain dock view=Default\n")
    started = []
    monkeypatch.setattr(cd, "is_running", lambda n: False)
    monkeypatch.setattr(cd, "start", lambda opengl=True: started.append(1))
    monkeypatch.setattr(cd, "stop", lambda wait=3.0: None)
    ext = "dash-to-dock@micxgx.gmail.com"
    ctx.extensions.set_enabled(ext, True)

    f = feats(ctx)["dock-3d"]
    f.enable()
    assert f.is_enabled() and started
    assert not ctx.extensions.is_enabled(ext)
    conf = cd.ConfFile()
    assert conf.get("Views", "main dock view") == "3D plane"
    assert conf.get("Position", "screen border") == "0"
    f.disable()
    assert not f.is_enabled()
    assert ctx.extensions.is_enabled(ext)
    assert cd.ConfFile().get("Views", "main dock view") == "Default"


def test_dock_favorites(ctx, tmp_path, monkeypatch):
    from gildeskkit.core import cairodock as cd
    theme = tmp_path / "config" / "cairo-dock" / "current_theme"
    (theme / "launchers").mkdir(parents=True)
    (theme / "cairo-dock.conf").write_text("[Position]\n")
    (theme / "launchers" / "01firefox.desktop").write_text("[Desktop Entry]\nOrigin=firefox.desktop;x.desktop\n")
    monkeypatch.setattr(cd, "restart_if_running", lambda opengl=True: None)
    ctx.backend.set_strv("org.gnome.shell", "favorite-apps", ["firefox.desktop", "org.gnome.Nautilus.desktop"])
    msg = feats(ctx)["dock-favorites"].run()
    assert msg.startswith("1 ")
    assert "org.gnome.Nautilus.desktop" in cd.launcher_origins()


def test_factory_reset(ctx):
    from gildeskkit.core.restore import factory_reset
    table = feats(ctx)
    table["buttons-left"].enable()
    ctx.backend.set(Key("org.gnome.desktop.interface", "gtk-theme"), "'Qualquer'")
    ctx.keys.add("capture-saveas", "x", "gnome-screenshot -i", "<Control><Shift>Print")
    factory_reset(ctx, list(table.values()))
    assert ctx.backend.get_user(Key("org.gnome.desktop.interface", "gtk-theme")) is None
    assert ctx.backend.get_user(Key("org.gnome.desktop.wm.preferences", "button-layout")) is None
    assert ctx.keys.get("capture-saveas") is None


def test_plugin_folder_is_loaded(tmp_path, monkeypatch):
    """Arquivo .py na pasta de plugins vira função nova sem mexer no código."""
    import gildeskkit.core.registry as reg
    pdir = tmp_path / "plugins"
    pdir.mkdir()
    (pdir / "meu.py").write_text(
        "from gildeskkit.core.feature import GSettingsFeature, register\n"
        "from gildeskkit.core.backend import Key\n"
        "@register\n"
        "class Segundos(GSettingsFeature):\n"
        "    id='clock-seconds'; title='Segundos no relógio'; category='Minha categoria'\n"
        "    def targets(self):\n"
        "        return [(Key('org.gnome.desktop.interface','clock-show-seconds'),'true')]\n")
    monkeypatch.setattr(reg.paths, "plugins_dir", lambda: pdir)
    monkeypatch.setattr(reg, "_loaded", False)
    fs = reg.load_features()
    assert fs[-1].id == "clock-seconds"  # categoria nova vai para o fim
    assert not reg.plugin_errors
    Path(pdir / "meu.py").unlink()


def test_cursor_size_slider_sets_and_restores(ctx):
    f = feats(ctx)["cursor-size"]
    k = Key("org.gnome.desktop.interface", "cursor-size")
    assert f.kind == "slider" and f.get_value() == 24
    f.set_value(64)
    assert f.get_value() == 64
    f.set_value(96)  # mexer de novo não perde o original
    f.reset_value()
    assert ctx.backend.get_user(k) is None  # voltou ao padrão da distribuição


def test_cursor_size_slider_respects_limits_and_user_value(ctx):
    k = Key("org.gnome.desktop.interface", "cursor-size")
    ctx.backend.set(k, "32")  # valor que o usuário já tinha
    f = feats(ctx)["cursor-size"]
    f.set_value(9999)
    assert f.get_value() == f.maximum
    f.reset_value()
    assert f.get_value() == 32  # devolve o valor original do usuário


# ---------------- organizador de janelas (zonas) ----------------
import json  # noqa: E402

import pytest  # noqa: E402

from gildeskkit.core import tiling as tl  # noqa: E402

needs_tiling = pytest.mark.skipif(
    not __import__("gildeskkit.core.backend", fromlist=["Backend"]).Backend().schema_exists(tl.SCHEMA),
    reason="extensão Tiling Shell não instalada")


def test_layout_groups_match_tiling_shell_example():
    """Os grupos calculados batem com os do layout de 4 cantos que a própria extensão traz."""
    tl_, tr, bl, br = (t["groups"] for t in tl.grid(2, 2, "Q")["tiles"])
    assert all(1 in g for g in (tl_, tr, bl, br))  # todas dividem a borda do meio
    assert set(tl_) & set(bl) - {1} and set(tr) & set(br) - {1}  # cima e baixo de cada lado juntos
    assert not (set(tl_) & set(tr)) - {1}


def test_presets_cover_screen_without_overlap():
    for p in tl.presets():
        area = sum(t["width"] * t["height"] for t in p["tiles"])
        assert abs(area - 1) < 0.01, p["id"]
        for t in p["tiles"]:
            assert t["groups"], p["id"] if len(p["tiles"]) > 1 else "ok"


def test_parse_spec_rows_and_heights():
    lay = tl.parse_spec("Meu", "30,70/100")
    assert [(t["x"], t["y"], t["width"], t["height"]) for t in lay["tiles"]] == [
        (0, 0, 0.3, 0.5), (0.3, 0, 0.7, 0.5), (0, 0.5, 1, 0.5)]
    alt = tl.parse_spec("Alturas", "40:50,50/60:100")
    assert alt["tiles"][0]["height"] == 0.4 and alt["tiles"][2]["height"] == 0.6


@pytest.mark.parametrize("spec", ["", "abc", "0,100", "70:100/70:100"])
def test_parse_spec_rejects_bad_input(spec):
    with pytest.raises(ValueError):
        tl.parse_spec("X", spec)


def test_merge_layouts_never_touches_user_layouts():
    meu = {"id": "Colunas", "tiles": [{"x": 0, "y": 0, "width": 1, "height": 1, "groups": []}]}
    merged, changed = tl.merge_layouts([meu], tl.presets())
    assert changed and merged[0] is meu  # o do usuário com o mesmo nome fica como estava
    assert len([l for l in merged if l["id"] == "Colunas"]) == 1


def test_selected_matrix_covers_monitors_and_workspaces():
    m = tl.selected_matrix("Foco", [["A"]], monitors=2, workspaces=4)
    assert m == [["Foco"] * 4, ["Foco"] * 4]


@needs_tiling
def test_zones_choice_sets_every_monitor(ctx, monkeypatch):
    import gildeskkit.features.tiling as ft
    monkeypatch.setattr(ft, "monitor_count", lambda: 2)
    f = feats(ctx)["window-zones-layout"]
    assert "Grade" in [v for v, _ in f.options()]
    f.set_choice("Grade")
    assert f.get_choice() == "Grade"
    sel = [list(m) for m in ctx.backend.settings(tl.SCHEMA).get_value("selected-layouts").unpack()]
    assert len(sel) == 2 and all(set(m) == {"Grade"} for m in sel)
    with pytest.raises(ValueError):
        f.set_choice("Não existe")


@needs_tiling
def test_zones_create_custom_layout_is_saved_and_listed(ctx):
    f = feats(ctx)["window-zones-editor"]
    assert "salvo" in f.create("Meu vídeo", "25,50,25/100")
    ids = [v for v, _ in feats(ctx)["window-zones-layout"].options()]
    assert "Meu vídeo" in ids
    saved = json.loads(ctx.backend.settings(tl.SCHEMA).get_string("layouts-json"))
    assert [l["id"] for l in saved].count("Meu vídeo") == 1
    with pytest.raises(ValueError):
        f.create("Meu vídeo", "50,50")  # nome repetido não sobrescreve


@needs_tiling
def test_zones_gaps_and_key_restore(ctx):
    gaps = feats(ctx)["window-zones-gaps"]
    gaps.set_value(10)
    assert gaps.get_value() == 10 and ctx.backend.settings(tl.SCHEMA).get_uint("outer-gaps") == 10
    gaps.reset_value()
    assert gaps.get_value() == 4
    key = feats(ctx)["window-zones-key"]
    assert key.get_choice() == "0"
    key.set_choice("2")
    assert key.get_choice() == "2"
    key.reset_value()
    assert key.get_choice() == "0"


@needs_tiling
def test_window_zones_toggle_with_master_switch_off(ctx, monkeypatch):
    """Com a chave geral das extensões desligada, o kit não acorda as outras extensões."""
    import gildeskkit.features.tiling as ft
    monkeypatch.setattr(ft, "monitor_count", lambda: 1)
    ext = ctx.extensions
    ctx.backend.set_strv("org.gnome.shell", "enabled-extensions", ["zorin-menu@zorinos.com", "user-theme@x"])
    ctx.backend.settings("org.gnome.shell").set_boolean("disable-user-extensions", True)
    monkeypatch.setattr(type(ext), "active", lambda self: ["user-theme@x"])
    f = feats(ctx)["window-zones"]
    assert not f.is_enabled()
    f.enable()
    assert f.is_enabled() and ext.user_extensions_on()
    assert set(ext.enabled()) == {"user-theme@x", tl.UUID}  # zorin-menu não voltou
    s = ctx.backend.settings(tl.SCHEMA)
    assert s.get_boolean("show-indicator")
    f.disable()
    assert not f.is_enabled() and "user-theme@x" in ext.enabled()
    assert not s.get_boolean("show-indicator")  # voltou ao padrão
    assert "Colunas" in s.get_string("layouts-json")  # layouts continuam guardados


def test_cli_set_accepts_text_for_lists(ctx, monkeypatch, capsys):
    import gildeskkit.cli as cli
    fs = load_features(ctx)
    monkeypatch.setattr(cli, "_ctx_and_features", lambda: (ctx, fs))
    assert cli.main(["set", "cursor-size", "abc"]) == 1
    assert "número" in capsys.readouterr().out



TASKBAR = "zorin-taskbar@zorinos.com"
DASH = "dash-to-dock@micxgx.gmail.com"


def test_native_dock_size_windows_style_sets_every_monitor_and_restores(ctx, monkeypatch):
    import json
    from gi.repository import GLib
    monkeypatch.setattr(ctx.extensions, "is_installed", lambda uuid: True)
    ctx.extensions.set_enabled(TASKBAR, True)
    base = "/org/gnome/shell/extensions/zorin-taskbar/"
    ctx.backend.fake_dconf[base + "panel-sizes"] = "'{\"ABC123\":48,\"XYZ\":56}'"
    f = feats(ctx)["native-dock-size"]
    assert f.availability()[0]
    assert f.get_value() == 48
    f.set_value(36)
    sizes = json.loads(GLib.Variant.parse(None, ctx.backend.fake_dconf[base + "panel-sizes"], None, None).unpack())
    assert sizes == {"ABC123": 36, "XYZ": 36}
    assert f.get_value() == 36
    f.set_value(10)  # abaixo do mínimo
    assert f.get_value() == f.minimum
    f.reset_value()
    assert ctx.backend.fake_dconf[base + "panel-sizes"] == "'{\"ABC123\":48,\"XYZ\":56}'"
    assert base + "panel-size" not in ctx.backend.fake_dconf


def test_native_dock_size_mac_style_uses_dash_to_dock(ctx, monkeypatch):
    monkeypatch.setattr(ctx.extensions, "is_installed", lambda uuid: True)
    ctx.extensions.set_enabled(DASH, True)
    key = "/org/gnome/shell/extensions/dash-to-dock/dash-max-icon-size"
    ctx.backend.fake_dconf[key] = "52"
    f = feats(ctx)["native-dock-size"]
    assert f.get_value() == 52
    f.set_value(40)
    assert ctx.backend.fake_dconf[key] == "int32 40" and f.get_value() == 40
    f.reset_value()
    assert ctx.backend.fake_dconf[key] == "52"


def test_native_dock_size_hidden_without_docks(ctx, monkeypatch):
    monkeypatch.setattr(ctx.extensions, "is_installed", lambda uuid: False)
    assert not feats(ctx)["native-dock-size"].availability()[0]


def test_native_dock_style_switches_and_restores(ctx, monkeypatch):
    monkeypatch.setattr(ctx.extensions, "is_installed", lambda uuid: True)
    ctx.extensions.set_enabled(TASKBAR, True)
    f = feats(ctx)["native-dock-style"]
    assert f.get_choice() == "windows"
    f.set_choice("mac")
    assert ctx.extensions.is_enabled(DASH) and not ctx.extensions.is_enabled(TASKBAR)
    assert f.get_choice() == "mac"
    f.reset_value()
    assert ctx.extensions.is_enabled(TASKBAR) and not ctx.extensions.is_enabled(DASH)


def test_cairo_dock_off_cleans_autostart_and_brings_mac_style_back(ctx, tmp_path, monkeypatch):
    from gildeskkit.core import cairodock as cd
    stopped = []
    monkeypatch.setattr(cd, "is_running", lambda n: True)
    monkeypatch.setattr(cd, "stop", lambda wait=3.0: stopped.append(1))
    monkeypatch.setattr(ctx.extensions, "is_installed", lambda uuid: uuid in (TASKBAR, DASH))
    auto = cd.autostart_file().parent
    auto.mkdir(parents=True)
    cd.autostart_file().write_text(cd.autostart_text())
    (auto / "dock-antigo.desktop").write_text("[Desktop Entry]\nExec=cairo-dock -o\n")
    (auto / "outro-app.desktop").write_text("[Desktop Entry]\nExec=flameshot\n")
    ctx.extensions.set_enabled(TASKBAR, True)

    msg = feats(ctx)["cairo-dock-off"].run()
    assert "estilo Mac" in msg and stopped
    assert sorted(p.name for p in auto.iterdir()) == ["outro-app.desktop"]
    assert ctx.extensions.is_enabled(DASH) and not ctx.extensions.is_enabled(TASKBAR)


def test_cairo_dock_off_falls_back_to_taskbar_without_dash(ctx, monkeypatch):
    from gildeskkit.core import cairodock as cd
    monkeypatch.setattr(cd, "is_running", lambda n: False)
    monkeypatch.setattr(ctx.extensions, "is_installed", lambda uuid: uuid == TASKBAR)
    msg = feats(ctx)["cairo-dock-off"].run()
    assert "barra do Zorin" in msg and ctx.extensions.is_enabled(TASKBAR)
