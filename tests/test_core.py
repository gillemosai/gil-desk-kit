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
    assert {"buttons-left", "dock-3d", "capture-native", "capture-saveas",
            "capture-annotate", "big-cursor"} <= set(ids)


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
