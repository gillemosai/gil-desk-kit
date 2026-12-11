"""Testes das miniaturas na janela de abrir arquivos (core/filepicker e features/filepicker)."""
from __future__ import annotations

from gildeskkit.core import filepicker as fp
from gildeskkit.core.registry import by_id, load_features


def _patch_env(monkeypatch, *, installed=True, webp=True, desktop="zorin:GNOME"):
    restarts: list[bool] = []
    monkeypatch.setattr(fp, "kde_portal_installed", lambda: installed)
    monkeypatch.setattr(fp, "kio_thumbnailer_installed", lambda: installed)
    monkeypatch.setattr(fp, "webp_plugin_installed", lambda: webp)
    monkeypatch.setattr(fp, "desktop", lambda: desktop)
    monkeypatch.setattr(fp, "restart_portals", lambda include_main=True: restarts.append(include_main))
    return restarts


def test_portal_conf_path_matches_current_desktop(ctx, monkeypatch):
    monkeypatch.setattr(fp, "desktop", lambda: "zorin:GNOME")
    assert fp.portal_conf_path().name == "zorin-portals.conf"
    assert fp.portal_conf_path("ubuntu:GNOME").name == "ubuntu-portals.conf"
    assert fp.portal_conf_path("GNOME").name == "gnome-portals.conf"
    assert fp.portal_conf_path("").name == "portals.conf"


def test_inifile_preserves_kde_sections_comments_and_dollar_e(tmp_path):
    p = tmp_path / "kdeglobals"
    p.write_text(
        "# Comentário\n"
        "[Colors:Header][Inactive]\n"
        "BackgroundNormal=42,46,50\n\n"
        "[DirSelect Dialog]\n"
        "History Items[$e]=file:$HOME/Imagens\n\n"
        "[KFileDialog Settings]\n"
        "Show Inline Previews=false\n"
        "View Style=Detail\n",
        encoding="utf-8",
    )
    ini = fp.IniFile(p)
    assert ini.get("KFileDialog Settings", "Show Inline Previews") == "false"
    ini.set("KFileDialog Settings", "Show Inline Previews", "true")
    ini.set("KFileDialog Settings", "View Style", "Simple")
    ini.set("PreviewSettings", "Plugins", "imagethumbnail,ffmpegthumbs")
    ini.save()

    text = p.read_text(encoding="utf-8")
    assert "# Comentário" in text
    assert "[Colors:Header][Inactive]" in text
    assert "History Items[$e]=file:$HOME/Imagens" in text
    assert "Show Inline Previews=true" in text
    assert "View Style=Simple" in text
    assert "[PreviewSettings]\nPlugins=imagethumbnail,ffmpegthumbs" in text


def test_merge_preview_plugins_keeps_custom_and_adds_defaults():
    merged = fp.merge_preview_plugins("meu_plugin,imagethumbnail")
    parts = merged.split(",")
    assert parts[0] == "meu_plugin"
    assert "ffmpegthumbs" in parts
    assert parts.count("imagethumbnail") == 1


def test_filepicker_unavailable_without_packages(ctx, monkeypatch):
    _patch_env(monkeypatch, installed=False)
    f = by_id(load_features(ctx))["filepicker-thumbnails"]
    ok, why = f.availability()
    assert not ok
    assert "xdg-desktop-portal-kde" in why or "kio-extras" in why


def test_filepicker_warns_when_webp_plugin_missing(ctx, monkeypatch):
    _patch_env(monkeypatch, installed=True, webp=False)
    f = by_id(load_features(ctx))["filepicker-thumbnails"]
    assert f.availability()[0]
    warn = f.warning()
    assert warn and ".webp" in warn

    _patch_env(monkeypatch, installed=True, webp=True)
    assert f.warning() is None


def test_filepicker_detects_kde_portal_with_previews_off_as_disabled(ctx, monkeypatch):
    """Mesmo com FileChooser=kde, se Show Inline Previews=false a função consta como desligada."""
    _patch_env(monkeypatch)
    fp.configure_portal_kde()
    kg = fp.IniFile(fp.kdeglobals_path())
    kg.set(fp.DIALOG_SECTION, "Show Inline Previews", "false")
    kg.save()

    f = by_id(load_features(ctx))["filepicker-thumbnails"]
    assert fp.portal_uses_kde()
    assert not f.is_enabled()


def test_filepicker_enable_and_disable_from_clean_system(ctx, monkeypatch):
    restarts = _patch_env(monkeypatch)
    f = by_id(load_features(ctx))["filepicker-thumbnails"]
    assert not f.is_enabled()

    f.enable()
    assert f.is_enabled()
    assert restarts == [True]
    assert fp.portal_conf_path().is_file()
    portal_ini = fp.IniFile(fp.portal_conf_path())
    assert portal_ini.get("preferred", "default") == "gnome;gtk;"
    assert portal_ini.get("preferred", "org.freedesktop.impl.portal.FileChooser") == "kde;"

    kg = fp.IniFile(fp.kdeglobals_path())
    assert kg.get(fp.DIALOG_SECTION, "Show Inline Previews") == "true"
    assert kg.get(fp.DIALOG_SECTION, "View Style") == "Simple"
    assert "imagethumbnail" in (kg.get(fp.PREVIEW_SECTION, "Plugins") or "")
    assert fp.read_icon_size() == 128

    f.disable()
    assert not f.is_enabled()
    assert not fp.portal_conf_path().exists()  # remove o arquivo criado pelo kit
    assert fp.IniFile(fp.kdeglobals_path()).get(fp.DIALOG_SECTION, "Show Inline Previews") is None
    assert restarts == [True, True]


def test_filepicker_enable_fixes_existing_config_and_restores_on_disable(ctx, monkeypatch):
    restarts = _patch_env(monkeypatch)
    # Simula o estado inicial com portal KDE já configurado, mas miniaturas desligadas e ícones 64px
    fp.configure_portal_kde()
    orig_portal = fp.portal_conf_path().read_text(encoding="utf-8")

    kg = fp.IniFile(fp.kdeglobals_path())
    kg.set(fp.DIALOG_SECTION, "Show Inline Previews", "false")
    kg.set(fp.DIALOG_SECTION, "View Style", "Detail")
    kg.save()

    rc = fp.IniFile(fp.portal_kderc_path())
    rc.set(fp.DIALOG_SECTION, "Show Inline Previews", "false")
    rc.set(fp.DIALOG_SECTION, "iconViewIconSize", "64")
    rc.save()

    f = by_id(load_features(ctx))["filepicker-thumbnails"]
    assert not f.is_enabled()

    f.enable()
    assert f.is_enabled()
    assert fp.IniFile(fp.portal_kderc_path()).get(fp.DIALOG_SECTION, "Show Inline Previews") is None
    assert fp.read_icon_size() == 128

    f.disable()
    assert not f.is_enabled()
    assert fp.portal_conf_path().read_text(encoding="utf-8") == orig_portal
    assert fp.IniFile(fp.kdeglobals_path()).get(fp.DIALOG_SECTION, "Show Inline Previews") == "false"
    assert fp.IniFile(fp.kdeglobals_path()).get(fp.DIALOG_SECTION, "View Style") == "Detail"
    assert fp.read_icon_size() == 64
    assert len(restarts) == 2


def test_filepicker_thumbnail_size_slider_sets_clamps_and_restores(ctx, monkeypatch):
    restarts = _patch_env(monkeypatch)
    rc = fp.IniFile(fp.portal_kderc_path())
    rc.set(fp.DIALOG_SECTION, "iconViewIconSize", "96")
    rc.save()

    slider = by_id(load_features(ctx))["filepicker-thumbnail-size"]
    assert slider.kind == "slider"
    assert slider.get_value() == 96

    slider.set_value(192)
    assert slider.get_value() == 192
    assert restarts == [False]

    slider.set_value(999)
    assert slider.get_value() == slider.maximum

    slider.reset_value()
    assert slider.get_value() == 96


def test_snapshot_includes_portal_and_kde_files(ctx, monkeypatch):
    _patch_env(monkeypatch)
    from gildeskkit.core import cairodock as cd
    from gildeskkit.core.restore import restore_snapshot, take_snapshot

    monkeypatch.setattr(cd, "stop", lambda: None)
    monkeypatch.setattr(cd, "start", lambda: None)

    kg = fp.IniFile(fp.kdeglobals_path())
    kg.set(fp.DIALOG_SECTION, "Show Inline Previews", "false")
    kg.save()

    snap = take_snapshot(ctx, label="teste")
    f = by_id(load_features(ctx))["filepicker-thumbnails"]
    f.enable()
    assert f.is_enabled()

    restore_snapshot(ctx, snap)
    assert not fp.portal_conf_path().exists()
    assert fp.IniFile(fp.kdeglobals_path()).get(fp.DIALOG_SECTION, "Show Inline Previews") == "false"
