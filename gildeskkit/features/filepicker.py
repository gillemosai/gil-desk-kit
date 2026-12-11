"""Miniaturas na janela de abrir arquivos (navegador e outros apps)."""
from __future__ import annotations

from gildeskkit.core import filepicker as fp
from gildeskkit.core.backend import Key
from gildeskkit.core.feature import Feature, Slider, register

CATEGORY = "Produtividade"
GTK4_VIEW_KEY = Key("org.gtk.gtk4.Settings.FileChooser", "view-type")


class _FilePickerBase:
    category = CATEGORY

    def check(self):
        if not fp.kde_portal_installed() or not fp.kio_thumbnailer_installed():
            return False, f"Requer o seletor KDE com miniaturas: {fp.install_packages_hint()}"
        return True, ""


@register
class FilePickerThumbnails(_FilePickerBase, Feature):
    id = "filepicker-thumbnails"
    title = "Miniaturas ao abrir arquivos no navegador"
    subtitle = "Mostra prévia de imagens e vídeos na janela de upload sem precisar abrir o Arquivos antes"
    icon = "image-x-generic-symbolic"
    order = 50

    def warning(self) -> str | None:
        if fp.kde_portal_installed() and fp.kio_thumbnailer_installed() and not fp.webp_plugin_installed():
            return f"Para miniaturas de imagens .webp, instale: {fp.webp_install_hint()}"
        return None

    def is_enabled(self) -> bool:
        return fp.portal_uses_kde() and fp.inline_previews_enabled()

    def enable(self) -> None:
        portal_file = fp.portal_conf_path()
        kg_file = fp.kdeglobals_path()
        rc_file = fp.portal_kderc_path()

        # Guarda o estado original antes de alterar (só na primeira vez)
        self.remember("portal_path", str(portal_file))
        self.remember("portal_existed", portal_file.is_file())
        self.remember(
            "portal_content",
            portal_file.read_text(encoding="utf-8", errors="ignore") if portal_file.is_file() else None,
        )

        kg = fp.IniFile(kg_file)
        self.remember("kg_inline_previews", kg.get(fp.DIALOG_SECTION, "Show Inline Previews"))
        self.remember("kg_view_style", kg.get(fp.DIALOG_SECTION, "View Style"))
        self.remember("kg_preview_plugins", kg.get(fp.PREVIEW_SECTION, "Plugins"))

        rc = fp.IniFile(rc_file)
        self.remember("rc_inline_previews", rc.get(fp.DIALOG_SECTION, "Show Inline Previews"))
        self.remember("rc_icon_size", rc.get(fp.DIALOG_SECTION, "iconViewIconSize"))

        if self.b.available(GTK4_VIEW_KEY):
            self.remember_key(GTK4_VIEW_KEY)

        # 1. Rota FileChooser -> kde no xdg-desktop-portal (mantém GNOME para todo o resto)
        fp.configure_portal_kde(portal_file)

        # 2. Liga miniaturas em grade e plugins de prévia no kdeglobals
        kg.set(fp.DIALOG_SECTION, "Show Inline Previews", "true")
        kg.set(fp.DIALOG_SECTION, "View Style", "Simple")
        kg.set(fp.PREVIEW_SECTION, "Plugins", fp.merge_preview_plugins(kg.get(fp.PREVIEW_SECTION, "Plugins")))
        kg.save()

        # 3. Remove eventual override desligado no xdg-desktop-portal-kderc e ajusta tamanho confortável
        rc.remove(fp.DIALOG_SECTION, "Show Inline Previews")
        default_size = int(self.option("icon_size", fp.DEFAULT_ICON_SIZE))
        current_size = fp.read_icon_size(rc_file, default=0)
        if current_size < 96:
            rc.set(fp.DIALOG_SECTION, "iconViewIconSize", str(default_size))
        rc.save()

        # 4. Para apps que abrem o seletor GTK4 direto, mantém visualização em grade
        if self.b.available(GTK4_VIEW_KEY):
            self.b.set(GTK4_VIEW_KEY, "'grid'")

        fp.restart_portals(include_main=True)

    def disable(self) -> None:
        portal_file = fp.portal_conf_path()
        saved_path = self.recall("portal_path")
        if saved_path:
            portal_file = type(portal_file)(saved_path)

        if self.ctx.state.has(self.id, "portal_existed"):
            if self.recall("portal_existed"):
                content = self.recall("portal_content")
                if content is not None:
                    portal_file.parent.mkdir(parents=True, exist_ok=True)
                    portal_file.write_text(content, encoding="utf-8")
            elif portal_file.exists():
                portal_file.unlink()
        elif portal_file.is_file():
            ini = fp.IniFile(portal_file)
            ini.remove(fp.PORTAL_SECTION, fp.PORTAL_KEY)
            ini.save()

        kg = fp.IniFile(fp.kdeglobals_path())
        for state_key, (section, ini_key) in (
            ("kg_inline_previews", (fp.DIALOG_SECTION, "Show Inline Previews")),
            ("kg_view_style", (fp.DIALOG_SECTION, "View Style")),
            ("kg_preview_plugins", (fp.PREVIEW_SECTION, "Plugins")),
        ):
            if self.ctx.state.has(self.id, state_key):
                orig = self.recall(state_key)
                if orig is None:
                    kg.remove(section, ini_key)
                else:
                    kg.set(section, ini_key, orig)
            elif ini_key == "Show Inline Previews":
                kg.set(section, ini_key, "false")
        kg.save()

        rc = fp.IniFile(fp.portal_kderc_path())
        for state_key, ini_key in (
            ("rc_inline_previews", "Show Inline Previews"),
            ("rc_icon_size", "iconViewIconSize"),
        ):
            if self.ctx.state.has(self.id, state_key):
                orig = self.recall(state_key)
                if orig is None:
                    rc.remove(fp.DIALOG_SECTION, ini_key)
                else:
                    rc.set(fp.DIALOG_SECTION, ini_key, orig)
        rc.save()

        if self.b.available(GTK4_VIEW_KEY) and self.ctx.state.has(self.id, GTK4_VIEW_KEY.ident):
            self.restore_key(GTK4_VIEW_KEY)

        self.forget()
        fp.restart_portals(include_main=True)


@register
class FilePickerThumbnailSize(_FilePickerBase, Slider):
    id = "filepicker-thumbnail-size"
    title = "Tamanho das miniaturas ao abrir arquivos"
    subtitle = "Arraste para aumentar ou diminuir as prévias na janela de upload"
    icon = "zoom-in-symbolic"
    order = 51
    minimum, maximum, step, default = 64, 256, 16, fp.DEFAULT_ICON_SIZE
    unit = "px"
    marks = (64, 96, 128, 192, 256)

    def get_value(self) -> int:
        val = fp.read_icon_size(default=self.default)
        return max(self.minimum, min(self.maximum, val))

    def set_value(self, value: int) -> None:
        value = max(self.minimum, min(self.maximum, int(value)))
        rc = fp.IniFile(fp.portal_kderc_path())
        self.remember("rc_icon_size", rc.get(fp.DIALOG_SECTION, "iconViewIconSize"))
        rc.set(fp.DIALOG_SECTION, "iconViewIconSize", str(value))
        rc.save()
        fp.restart_portals(include_main=False)

    def reset_value(self) -> None:
        rc = fp.IniFile(fp.portal_kderc_path())
        if self.ctx.state.has(self.id, "rc_icon_size"):
            orig = self.recall("rc_icon_size")
            if orig is None:
                rc.remove(fp.DIALOG_SECTION, "iconViewIconSize")
            else:
                rc.set(fp.DIALOG_SECTION, "iconViewIconSize", orig)
        else:
            rc.set(fp.DIALOG_SECTION, "iconViewIconSize", str(self.default))
        rc.save()
        self.forget()
        fp.restart_portals(include_main=False)
