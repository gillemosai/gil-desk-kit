"""Janela do Gil Desk Kit (GTK4 + libadwaita).

A tela é montada automaticamente a partir das funções registradas: uma seção
por categoria, um interruptor por função e um botão por ação. Função nova
aparece aqui sem precisar mexer neste arquivo.
"""
from __future__ import annotations

import threading
import traceback

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gio, GLib, Gtk  # noqa: E402

from gildeskkit import APP_ID, APP_NAME, REPO_URL, VERSION  # noqa: E402
from gildeskkit.core import paths, system  # noqa: E402
from gildeskkit.core.feature import Context  # noqa: E402
from gildeskkit.core.profiles import PROFILES, apply_profile  # noqa: E402
from gildeskkit.core.registry import by_id, load_features, plugin_errors  # noqa: E402
from gildeskkit.core.restore import (factory_reset, install_snapshot,  # noqa: E402
                                     restore_snapshot, take_snapshot, turn_off_all)

CURSORS_REPO = "https://github.com/gillemosai/gillemosai-cursor-themes"


class Window(Adw.ApplicationWindow):
    def __init__(self, app: Adw.Application) -> None:
        super().__init__(application=app, title=APP_NAME)
        self.set_default_size(820, 900)
        self.busy = False
        self.rows: dict[str, tuple[Adw.ActionRow, Gtk.Switch, int]] = {}
        self.sliders: dict[str, dict] = {}
        self.choices: dict[str, dict] = {}
        self._load()

        self.toasts = Adw.ToastOverlay()
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        root.append(self._header())
        self.page = Adw.PreferencesPage()
        self.page.set_vexpand(True)
        root.append(self.page)
        self.toasts.set_child(root)
        self.set_content(self.toasts)
        self._build()
        self.refresh()

    # ---------- dados ----------
    def _load(self) -> None:
        self.ctx = Context()
        self.features = load_features(self.ctx)

    # ---------- cabeçalho ----------
    def _header(self) -> Adw.HeaderBar:
        hb = Adw.HeaderBar()
        hb.set_title_widget(Adw.WindowTitle(title=APP_NAME,
                                            subtitle="Visual e atalhos com um clique"))
        self.spinner = Gtk.Spinner()
        hb.pack_end(self._menu_button())
        refresh = Gtk.Button(icon_name="view-refresh-symbolic", tooltip_text="Atualizar")
        refresh.connect("clicked", lambda *_: self.refresh(reload=True))
        hb.pack_end(refresh)
        hb.pack_start(self.spinner)
        return hb

    def _menu_button(self) -> Gtk.MenuButton:
        menu = Gio.Menu()
        menu.append("Abrir pasta de plugins", "win.plugins")
        menu.append("Abrir configurações (config.json)", "win.config")
        menu.append("Projeto no GitHub", "win.github")
        menu.append(f"Sobre o {APP_NAME}", "win.about")
        for name, cb in (("plugins", self._open_plugins), ("config", self._open_config),
                         ("github", lambda *_: self._open_uri(REPO_URL)), ("about", self._about)):
            act = Gio.SimpleAction.new(name, None)
            act.connect("activate", cb)
            self.add_action(act)
        return Gtk.MenuButton(icon_name="open-menu-symbolic", menu_model=menu, tooltip_text="Menu")

    # ---------- montagem da tela ----------
    def _build(self) -> None:
        self.page.add(self._system_group())
        self.page.add(self._profiles_group())
        groups: dict[str, Adw.PreferencesGroup] = {}
        for f in self.features:
            if f.category not in groups:
                g = Adw.PreferencesGroup(title=f.category)
                groups[f.category] = g
                self.page.add(g)
            groups[f.category].add(self._feature_row(f))
        self.page.add(self._restore_group())

    def _system_group(self) -> Adw.PreferencesGroup:
        g = Adw.PreferencesGroup()
        d = system.distro().get("PRETTY_NAME", "Linux")
        shell = system.gnome_shell_version()
        sub = f"GNOME {shell} · sessão {system.session_type().upper()}" if shell else \
              f"sessão {system.session_type().upper()}"
        row = Adw.ActionRow(title=d, subtitle=sub)
        row.add_prefix(Gtk.Image.new_from_icon_name("computer-symbolic"))
        g.add(row)
        if not system.is_gnome():
            warn = Adw.ActionRow(title="Este kit foi feito para o GNOME",
                                 subtitle="Em outros ambientes algumas funções podem não aparecer.")
            warn.add_prefix(Gtk.Image.new_from_icon_name("dialog-warning-symbolic"))
            g.add(warn)
        for err in plugin_errors:
            r = Adw.ActionRow(title="Plugin com erro", subtitle=err)
            r.add_prefix(Gtk.Image.new_from_icon_name("dialog-error-symbolic"))
            g.add(r)
        return g

    def _profiles_group(self) -> Adw.PreferencesGroup:
        g = Adw.PreferencesGroup(title="Perfis rápidos",
                                 description="Liga várias funções de uma vez")
        for p in PROFILES.values():
            row = Adw.ActionRow(title=p.title, subtitle=p.subtitle)
            row.add_prefix(Gtk.Image.new_from_icon_name(p.icon))
            btn = Gtk.Button(label="Aplicar", valign=Gtk.Align.CENTER)
            if p.id == "visual-mac":
                btn.add_css_class("suggested-action")
            btn.connect("clicked", self._on_profile, p.id)
            row.add_suffix(btn)
            row.set_activatable_widget(btn)
            g.add(row)
        return g

    def _feature_row(self, f) -> Adw.ActionRow:
        row = Adw.ActionRow(title=f.title, subtitle=f.subtitle)
        if hasattr(row, "set_use_markup"):
            row.set_use_markup(False)  # textos com < > & aparecem como estão
        row.add_prefix(Gtk.Image.new_from_icon_name(f.icon))
        warn = f.warning()
        if warn:
            icon = Gtk.Image.new_from_icon_name("dialog-warning-symbolic")
            icon.set_tooltip_text(warn)
            row.add_suffix(icon)
        if f.kind == "action":
            btn = Gtk.Button(label=f.button_label, valign=Gtk.Align.CENTER)
            btn.connect("clicked", self._on_action, f.id)
            row.add_suffix(btn)
            row.set_activatable_widget(btn)
            self.rows[f.id] = (row, btn, 0)
        elif f.kind == "slider":
            self._slider_widgets(f, row)
        elif f.kind == "choice":
            self._choice_widgets(f, row)
        else:
            sw = Gtk.Switch(valign=Gtk.Align.CENTER)
            hid = sw.connect("state-set", self._on_switch, f.id)
            row.add_suffix(sw)
            row.set_activatable_widget(sw)
            self.rows[f.id] = (row, sw, hid)
        return row

    def _slider_widgets(self, f, row: Adw.ActionRow) -> None:
        """Barra deslizante: muda na hora, enquanto arrasta, como o volume."""
        scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, f.minimum, f.maximum, f.step)
        scale.set_size_request(220, -1)
        scale.set_valign(Gtk.Align.CENTER)
        scale.set_draw_value(False)
        scale.set_round_digits(0)
        for m in f.marks:
            scale.add_mark(m, Gtk.PositionType.BOTTOM, None)
        label = Gtk.Label(label="", width_chars=6, xalign=1.0, valign=Gtk.Align.CENTER)
        label.add_css_class("numeric")
        reset = Gtk.Button(icon_name="edit-undo-symbolic", valign=Gtk.Align.CENTER,
                           tooltip_text="Voltar ao padrão")
        reset.add_css_class("flat")
        info = {"scale": scale, "label": label, "reset": reset, "timer": 0, "unit": f.unit}
        info["hid"] = scale.connect("value-changed", self._on_slider, f.id)
        reset.connect("clicked", self._on_slider_reset, f.id)
        row.add_suffix(label)
        row.add_suffix(scale)
        row.add_suffix(reset)
        self.sliders[f.id] = info
        self.rows[f.id] = (row, scale, 0)

    def _choice_widgets(self, f, row: Adw.ActionRow) -> None:
        """Caixa de seleção: escolher uma opção da lista aplica na hora."""
        model = Gtk.StringList.new([])
        drop = Gtk.DropDown(model=model, valign=Gtk.Align.CENTER)
        reset = Gtk.Button(icon_name="edit-undo-symbolic", valign=Gtk.Align.CENTER,
                           tooltip_text="Voltar ao padrão")
        reset.add_css_class("flat")
        info = {"drop": drop, "model": model, "values": [], "reset": reset}
        info["hid"] = drop.connect("notify::selected", self._on_choice, f.id)
        reset.connect("clicked", self._on_choice_reset, f.id)
        row.add_suffix(drop)
        row.add_suffix(reset)
        self.choices[f.id] = info
        self.rows[f.id] = (row, drop, 0)

    def _on_choice(self, drop: Gtk.DropDown, _pspec, fid: str) -> None:
        info = self.choices[fid]
        idx = drop.get_selected()
        if idx == Gtk.INVALID_LIST_POSITION or idx >= len(info["values"]):
            return
        value = info["values"][idx]
        try:
            f = by_id(self.features)[fid]
            if f.get_choice() != value:
                f.set_choice(value)
                info["reset"].set_sensitive(True)
        except Exception as exc:
            traceback.print_exc()
            self.toast(f"Erro: {exc}")

    def _on_choice_reset(self, _btn, fid: str) -> None:
        by_id(self.features)[fid].reset_value()
        self.refresh()

    def _on_slider(self, scale: Gtk.Scale, fid: str) -> None:
        info = self.sliders[fid]
        value = int(round(scale.get_value()))
        info["label"].set_label(f"{value} {info['unit']}")
        if info["timer"]:
            GLib.source_remove(info["timer"])

        def apply() -> bool:
            info["timer"] = 0
            try:
                by_id(self.features)[fid].set_value(value)
                info["reset"].set_sensitive(True)
            except Exception as exc:
                traceback.print_exc()
                self.toast(f"Erro: {exc}")
            return False

        info["timer"] = GLib.timeout_add(120, apply)  # evita gravar a cada pixel

    def _on_slider_reset(self, _btn, fid: str) -> None:
        by_id(self.features)[fid].reset_value()
        self.refresh()

    def _restore_group(self) -> Adw.PreferencesGroup:
        distro_name = system.distro().get("NAME", "da distribuição")
        g = Adw.PreferencesGroup(title="Restaurar",
                                 description="Três jeitos de voltar atrás. Nada é apagado sem confirmação.")
        items = [
            ("Desligar todas as funções do kit",
             "Cada função devolve o valor que existia antes de ser ligada",
             "Desligar tudo", "off_all", False),
            ("Voltar ao ponto salvo na instalação",
             "Restaura tema, atalhos, extensões e dock como estavam ao instalar o kit",
             "Restaurar", "snapshot", False),
            (f"Padrão de fábrica do {distro_name}",
             "Volta tema, ícones, botões, atalhos e extensões ao original da distribuição",
             "Restaurar original", "factory", True),
            ("Salvar ponto de restauração agora",
             f"Fica em {paths.snapshots_dir()}",
             "Salvar", "save", False),
        ]
        for title, sub, label, kind, destructive in items:
            row = Adw.ActionRow(title=title, subtitle=sub)
            btn = Gtk.Button(label=label, valign=Gtk.Align.CENTER)
            if destructive:
                btn.add_css_class("destructive-action")
            if kind == "snapshot":
                self.snapshot_btn = btn
            btn.connect("clicked", self._on_restore, kind)
            row.add_suffix(btn)
            g.add(row)
        bonus = Adw.ActionRow(title="Bônus: temas de cursor do gillemosai",
                              subtitle="DeltaOrange e outros cursores nerds para Linux")
        bonus.add_prefix(Gtk.Image.new_from_icon_name("input-mouse-symbolic"))
        link = Gtk.Button(label="Abrir", valign=Gtk.Align.CENTER)
        link.connect("clicked", lambda *_: self._open_uri(CURSORS_REPO))
        bonus.add_suffix(link)
        g.add(bonus)
        return g

    # ---------- atualização da tela ----------
    def refresh(self, reload: bool = False) -> None:
        if reload:
            self._load()
        table = by_id(self.features)
        for fid, (row, widget, hid) in self.rows.items():
            f = table.get(fid)
            if not f:
                continue
            ok, why = f.availability()
            row.set_subtitle(f.subtitle if ok else why)
            widget.set_sensitive(ok and not self.busy)
            if f.kind == "slider":
                info = self.sliders[fid]
                if ok and not info["timer"]:  # não mexe na barra enquanto o usuário arrasta
                    value = f.get_value()
                    info["scale"].handler_block(info["hid"])
                    info["scale"].set_value(value)
                    info["scale"].handler_unblock(info["hid"])
                    info["label"].set_label(f"{value} {f.unit}")
                    info["reset"].set_sensitive(value != f.default)
            elif f.kind == "choice" and ok:
                info = self.choices[fid]
                opts = f.options()
                info["drop"].handler_block(info["hid"])
                info["model"].splice(0, info["model"].get_n_items(), [n for _, n in opts])
                info["values"] = [v for v, _ in opts]
                cur = f.get_choice()
                if cur in info["values"]:
                    info["drop"].set_selected(info["values"].index(cur))
                info["drop"].handler_unblock(info["hid"])
            elif f.kind == "toggle":
                on = ok and f.is_enabled()
                widget.handler_block(hid)
                widget.set_active(on)
                widget.set_state(on)
                widget.handler_unblock(hid)
        if hasattr(self, "snapshot_btn"):
            self.snapshot_btn.set_sensitive(install_snapshot() is not None and not self.busy)

    # ---------- execução em segundo plano ----------
    def _job(self, work, done_msg: str | None = None) -> None:
        """Roda `work(ctx, table)` fora da tela (o dock pode levar alguns segundos)."""
        if self.busy:
            return
        self.busy = True
        self.spinner.start()
        self.refresh()

        def runner():
            msg, err = done_msg, None
            try:
                ctx = Context()
                feats = load_features(ctx)
                result = work(ctx, feats)
                if isinstance(result, str):
                    msg = result
                elif isinstance(result, list) and result:
                    msg = (done_msg or "Concluído") + " — avisos: " + "; ".join(result)
            except Exception as exc:
                err = str(exc) or exc.__class__.__name__
                traceback.print_exc()
            GLib.idle_add(self._job_done, msg, err)

        threading.Thread(target=runner, daemon=True).start()

    def _job_done(self, msg, err) -> bool:
        self.busy = False
        self.spinner.stop()
        self.refresh(reload=True)
        self.toast(f"Erro: {err}" if err else (msg or "Pronto"))
        return False

    def toast(self, text: str) -> None:
        t = Adw.Toast.new(text)
        t.set_timeout(4)
        self.toasts.add_toast(t)

    # ---------- eventos ----------
    def _on_switch(self, _sw, state: bool, fid: str) -> bool:
        def work(_ctx, feats):
            f = by_id(feats)[fid]
            if state and not f.is_enabled():
                f.enable()
            elif not state and f.is_enabled():
                f.disable()
            return f"{f.title}: {'ligado' if state else 'desligado'}"

        self._job(work)
        return True  # o estado real é aplicado no refresh

    def _on_action(self, _btn, fid: str) -> None:
        self._job(lambda _ctx, feats: by_id(feats)[fid].run())

    def _on_profile(self, _btn, pid: str) -> None:
        p = PROFILES[pid]
        self._job(lambda _ctx, feats: apply_profile(p, by_id(feats)), f"Perfil aplicado: {p.title}")

    def _on_restore(self, _btn, kind: str) -> None:
        if kind == "save":
            self._job(lambda ctx, _f: f"Ponto salvo: {take_snapshot(ctx).name}")
            return
        texts = {
            "off_all": ("Desligar todas as funções?",
                        "Cada função volta ao valor que existia antes de ser ligada.",
                        lambda ctx, feats: turn_off_all(feats), "Funções desligadas"),
            "snapshot": ("Voltar ao ponto da instalação?",
                         "Tema, atalhos, extensões e dock voltam a como estavam quando o kit foi instalado.",
                         lambda ctx, feats: restore_snapshot(ctx, install_snapshot()) or [],
                         "Ponto de instalação restaurado"),
            "factory": ("Voltar ao padrão de fábrica?",
                        "Desliga o kit e devolve tema, ícones, botões, atalhos de captura e extensões "
                        "ao original da distribuição. Extensões que você ligou por conta própria "
                        "também voltam ao padrão. Os temas instalados continuam no disco.",
                        lambda ctx, feats: factory_reset(ctx, feats), "Padrão de fábrica restaurado"),
        }
        heading, body, work, done = texts[kind]
        self._confirm(heading, body, kind == "factory", lambda: self._job(work, done))

    def _confirm(self, heading: str, body: str, destructive: bool, on_yes) -> None:
        if hasattr(Adw, "MessageDialog"):
            dlg = Adw.MessageDialog(transient_for=self, heading=heading, body=body)
            dlg.add_response("cancel", "Cancelar")
            dlg.add_response("ok", "Confirmar")
            dlg.set_response_appearance(
                "ok", Adw.ResponseAppearance.DESTRUCTIVE if destructive else Adw.ResponseAppearance.SUGGESTED)
            dlg.connect("response", lambda _d, r: on_yes() if r == "ok" else None)
            dlg.present()
        else:  # libadwaita muito antiga
            dlg = Gtk.MessageDialog(transient_for=self, modal=True, text=heading, secondary_text=body,
                                    buttons=Gtk.ButtonsType.OK_CANCEL)
            dlg.connect("response", lambda d, r: (d.destroy(), on_yes() if r == Gtk.ResponseType.OK else None))
            dlg.present()

    # ---------- menu ----------
    def _open_uri(self, uri: str) -> None:
        Gtk.show_uri(self, uri, 0)

    def _open_plugins(self, *_):
        d = paths.plugins_dir()
        d.mkdir(parents=True, exist_ok=True)
        self._open_uri(d.as_uri())

    def _open_config(self, *_):
        f = paths.kit_config_file()
        if not f.exists():
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text('{\n  "capture-annotate": {"binding": "<Super><Shift>s"},\n'
                         '  "big-cursor": {"size": 48}\n}\n')
        self._open_uri(f.as_uri())

    def _about(self, *_):
        if hasattr(Adw, "AboutWindow"):
            Adw.AboutWindow(transient_for=self, application_name=APP_NAME, application_icon=APP_ID,
                            version=VERSION, developer_name="Gil Lemos (@gillemosai)",
                            website=REPO_URL, issue_url=REPO_URL + "/issues",
                            license_type=Gtk.License.MIT_X11,
                            comments="Visual estilo macOS, dock 3D e capturas de tela no Linux com GNOME, "
                                     "tudo ligável e desligável com um clique.").present()


class App(Adw.Application):
    def __init__(self) -> None:
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.DEFAULT_FLAGS
                         if hasattr(Gio.ApplicationFlags, "DEFAULT_FLAGS") else Gio.ApplicationFlags.FLAGS_NONE)

    def do_activate(self) -> None:
        win = self.props.active_window or Window(self)
        win.present()


def run_app(argv: list[str]) -> int:
    return App().run(argv)
