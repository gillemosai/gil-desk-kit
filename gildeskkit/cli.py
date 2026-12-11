"""Linha de comando do Gil Desk Kit.

    gil-desk-kit                 abre o app
    gil-desk-kit list            lista as funções e se estão ligadas
    gil-desk-kit on  ID [ID...]  liga funções
    gil-desk-kit off ID [ID...]  desliga funções
    gil-desk-kit set ID VALOR    ajusta uma barra ou lista (ex.: set cursor-size 48)
    gil-desk-kit zones list      layouts do organizador de janelas (add, use, editor)
    gil-desk-kit run ID          executa uma ação (ex.: dock-favorites)
    gil-desk-kit profile ID      aplica um perfil (visual-mac, gravacao, ...)
    gil-desk-kit off-all         desliga todas as funções do kit
    gil-desk-kit snapshot        salva um ponto de restauração
    gil-desk-kit restore [ARQ]   volta ao ponto salvo (padrão: o da instalação)
    gil-desk-kit factory-reset   volta ao padrão de fábrica da distribuição
    gil-desk-kit dock-toggle     alterna o dock fixo / tela cheia (--fixo, --oculto, --info)
    gil-desk-kit doctor          mostra informações do sistema
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from gildeskkit import APP_NAME, VERSION


def _ctx_and_features():
    from gildeskkit.core.feature import Context
    from gildeskkit.core.registry import load_features

    ctx = Context()
    return ctx, load_features(ctx)


def cmd_list(_args) -> int:
    _ctx, feats = _ctx_and_features()
    cat = None
    for f in feats:
        if f.category != cat:
            cat = f.category
            print(f"\n== {cat} ==")
        ok, why = f.availability()
        if f.kind == "action":
            mark = "[ação]"
        elif f.kind == "slider" and ok:
            mark = f"[{f.get_value():>4}]"
        elif f.kind == "choice" and ok:
            mark = "[lista]"
        elif not ok:
            mark = "[ -- ]"
        else:
            mark = "[ ON ]" if f.is_enabled() else "[ off]"
        line = f"  {mark} {f.id:<22} {f.title}"
        if not ok:
            line += f"\n           ↳ {why}"
        print(line)
    from gildeskkit.core.registry import plugin_errors
    for err in plugin_errors:
        print(f"\n[plugin com erro] {err}")
    return 0


def _toggle(ids: list[str], on: bool) -> int:
    from gildeskkit.core.registry import by_id

    _ctx, feats = _ctx_and_features()
    table = by_id(feats)
    rc = 0
    for fid in ids:
        f = table.get(fid)
        if not f:
            print(f"Função desconhecida: {fid} (veja: gil-desk-kit list)")
            rc = 1
            continue
        ok, why = f.availability()
        if not ok:
            print(f"✗ {f.title}: {why}")
            rc = 1
            continue
        if f.kind in ("slider", "choice") and on:
            print(f"✗ {f.title} é uma barra ou lista: use “gil-desk-kit set {f.id} <valor>”.")
            rc = 1
            continue
        try:
            if on:
                f.enable() if not f.is_enabled() else None
            else:
                f.disable() if f.is_enabled() else None
            print(f"✓ {f.title}: {'ligada' if on else 'desligada'}")
        except Exception as exc:
            print(f"✗ {f.title}: {exc}")
            rc = 1
    return rc


def cmd_set(args) -> int:
    from gildeskkit.core.registry import by_id

    _ctx, feats = _ctx_and_features()
    f = by_id(feats).get(args.id)
    if not f or f.kind not in ("slider", "choice"):
        print(f"Barra ou lista desconhecida: {args.id}")
        return 1
    ok, why = f.availability()
    if not ok:
        print(f"✗ {why}")
        return 1
    if f.kind == "choice":
        try:
            f.set_choice(args.value)
        except ValueError as exc:
            print(f"✗ {exc}")
            return 1
        print(f"✓ {f.title}: {f.get_choice()}")
        return 0
    try:
        value = int(args.value)
    except ValueError:
        print(f"✗ {f.title}: use um número inteiro.")
        return 1
    if not f.minimum <= value <= f.maximum:
        print(f"✗ {f.title}: use um valor entre {f.minimum} e {f.maximum}.")
        return 1
    f.set_value(value)
    print(f"✓ {f.title}: {f.get_value()}{f.unit}")
    return 0


def cmd_zones(args) -> int:
    """Organizador de janelas: lista, cria e escolhe layouts."""
    from gildeskkit.core.registry import by_id

    _ctx, feats = _ctx_and_features()
    table = by_id(feats)
    layout, editor = table["window-zones-layout"], table["window-zones-editor"]
    ok, why = layout.availability()
    if not ok:
        print(f"✗ {why}")
        return 1
    try:
        if args.action == "list":
            atual = layout.get_choice()
            for value, name in layout.options():
                print(f"  {'*' if value == atual else ' '} {name}")
            return 0
        if args.action == "add":
            if len(args.rest) != 2:
                print("Use: gil-desk-kit zones add \"Nome\" \"30,70/100\"")
                return 1
            print("✓ " + editor.create(args.rest[0], args.rest[1]))
            return 0
        if args.action == "use":
            if len(args.rest) != 1:
                print("Use: gil-desk-kit zones use \"Nome do layout\"")
                return 1
            layout.set_choice(args.rest[0])
            print(f"✓ Layout ativo: {layout.get_choice()}")
            return 0
        if args.action == "editor":
            print(editor.run())
            return 0
    except (ValueError, RuntimeError) as exc:
        print(f"✗ {exc}")
        return 1
    return 1


def cmd_run(args) -> int:
    from gildeskkit.core.registry import by_id

    _ctx, feats = _ctx_and_features()
    f = by_id(feats).get(args.id)
    if not f or f.kind != "action":
        print(f"Ação desconhecida: {args.id}")
        return 1
    ok, why = f.availability()
    if not ok:
        print(f"✗ {why}")
        return 1
    print(f.run())
    return 0


def cmd_profile(args) -> int:
    from gildeskkit.core.profiles import PROFILES, apply_profile
    from gildeskkit.core.registry import by_id

    _ctx, feats = _ctx_and_features()
    p = PROFILES.get(args.id)
    if not p:
        print("Perfis: " + ", ".join(PROFILES))
        return 1
    notes = apply_profile(p, by_id(feats))
    print(f"✓ Perfil aplicado: {p.title}")
    for n in notes:
        print(f"  ! {n}")
    return 0


def cmd_off_all(_args) -> int:
    from gildeskkit.core.restore import turn_off_all

    _ctx, feats = _ctx_and_features()
    for n in turn_off_all(feats):
        print(f"  ! {n}")
    print("✓ Todas as funções do kit foram desligadas.")
    return 0


def cmd_snapshot(args) -> int:
    from gildeskkit.core.restore import take_snapshot

    ctx, _ = _ctx_and_features()
    print(f"✓ Ponto salvo: {take_snapshot(ctx, args.label)}")
    return 0


def cmd_restore(args) -> int:
    from gildeskkit.core.restore import install_snapshot, restore_snapshot

    ctx, _ = _ctx_and_features()
    snap = Path(args.file) if args.file else install_snapshot()
    if not snap or not snap.exists():
        print("Nenhum ponto salvo encontrado.")
        return 1
    restore_snapshot(ctx, snap)
    print(f"✓ Restaurado: {snap.name}")
    return 0


def cmd_factory(args) -> int:
    from gildeskkit.core.restore import factory_reset

    if not args.yes:
        resp = input("Voltar ao padrão de fábrica da distribuição? Isso desliga o kit e "
                     "reseta tema, atalhos e extensões. [s/N] ")
        if resp.strip().lower() not in ("s", "sim", "y", "yes"):
            print("Cancelado.")
            return 1
    ctx, feats = _ctx_and_features()
    for n in factory_reset(ctx, feats):
        print(f"  ! {n}")
    print("✓ Padrão de fábrica restaurado. Se algo do painel não voltar, saia e entre na sessão.")
    return 0


def cmd_doctor(_args) -> int:
    from gildeskkit.core import filepicker as fp
    from gildeskkit.core import system

    d = system.distro()
    print(f"{APP_NAME} {VERSION}")
    print(f"Distribuição : {d.get('PRETTY_NAME', '?')}")
    print(f"GNOME Shell  : {system.gnome_shell_version() or 'não encontrado'}")
    print(f"Sessão       : {system.session_type()}  ({system.desktop() or '?'})")
    print(f"Gerenciador  : {system.package_manager() or '?'}")
    for cmd in ("dconf", "cairo-dock", "gnome-screenshot", "flameshot", "wmctrl", "xprop", "git"):
        print(f"  {cmd:<17}: {'ok' if system.has_command(cmd) else 'não instalado'}")
    portal_ok = fp.kde_portal_installed() and fp.kio_thumbnailer_installed()
    print(f"  {'portal-kde':<17}: {'ok' if portal_ok else 'não instalado'}")
    print(f"  {'miniaturas-webp':<17}: {'ok' if fp.webp_plugin_installed() else 'opcional (não instalado)'}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="gil-desk-kit", description=f"{APP_NAME} {VERSION}")
    parser.add_argument("--version", action="version", version=VERSION)
    sub = parser.add_subparsers(dest="cmd")
    sub.add_parser("gui", help="abre o app (padrão)")
    sub.add_parser("list", help="lista funções").set_defaults(fn=cmd_list)
    p = sub.add_parser("on", help="liga funções")
    p.add_argument("ids", nargs="+")
    p.set_defaults(fn=lambda a: _toggle(a.ids, True))
    p = sub.add_parser("off", help="desliga funções")
    p.add_argument("ids", nargs="+")
    p.set_defaults(fn=lambda a: _toggle(a.ids, False))
    p = sub.add_parser("set", help="ajusta uma barra ou lista (ex.: set cursor-size 48)")
    p.add_argument("id")
    p.add_argument("value")
    p.set_defaults(fn=cmd_set)
    p = sub.add_parser("zones", help="organizador de janelas: list, add, use, editor")
    p.add_argument("action", choices=["list", "add", "use", "editor"])
    p.add_argument("rest", nargs="*")
    p.set_defaults(fn=cmd_zones)
    p = sub.add_parser("run", help="executa uma ação")
    p.add_argument("id")
    p.set_defaults(fn=cmd_run)
    p = sub.add_parser("profile", help="aplica um perfil")
    p.add_argument("id")
    p.set_defaults(fn=cmd_profile)
    sub.add_parser("off-all", help="desliga todas as funções").set_defaults(fn=cmd_off_all)
    p = sub.add_parser("snapshot", help="salva ponto de restauração")
    p.add_argument("--label", default="manual")
    p.set_defaults(fn=cmd_snapshot)
    p = sub.add_parser("restore", help="volta a um ponto salvo")
    p.add_argument("file", nargs="?")
    p.set_defaults(fn=cmd_restore)
    p = sub.add_parser("factory-reset", help="padrão de fábrica da distribuição")
    p.add_argument("--yes", action="store_true")
    p.set_defaults(fn=cmd_factory)
    sub.add_parser("doctor", help="informações do sistema").set_defaults(fn=cmd_doctor)
    p = sub.add_parser("dock-toggle", help="alterna o dock fixo / tela cheia")
    p.add_argument("opcoes", nargs="*", help="--fixo, --oculto, --ajustar ou --info")
    p.set_defaults(fn=lambda a: __import__("gildeskkit.core.docktoggle", fromlist=["main"]).main(a.opcoes))

    raw = sys.argv[1:] if argv is None else argv
    if raw and raw[0] == "dock-toggle":  # repassa --fixo/--oculto direto ao alternador
        from gildeskkit.core import docktoggle
        return docktoggle.main(raw[1:])
    args = parser.parse_args(argv)
    if getattr(args, "fn", None):
        return args.fn(args)
    from gildeskkit.ui.app import run_app

    return run_app(sys.argv[:1])
