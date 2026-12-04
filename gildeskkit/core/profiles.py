"""Perfis: conjuntos de funções aplicados com um clique.

Para criar um perfil novo, chame register_profile(...) em qualquer módulo de
funções ou plugin.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from gildeskkit.core.feature import Feature


@dataclass
class Profile:
    id: str
    title: str
    subtitle: str
    turn_on: list[str] = field(default_factory=list)
    turn_off: list[str] = field(default_factory=list)
    icon: str = "starred-symbolic"


PROFILES: dict[str, Profile] = {}


def register_profile(p: Profile) -> Profile:
    PROFILES[p.id] = p
    return p


register_profile(Profile(
    id="visual-mac",
    title="Visual estilo Mac completo",
    subtitle="Tema, ícones, cursor, botões à esquerda, dock 3D (com Super+Shift+D) e as 3 capturas",
    turn_on=["theme-whitesur", "icons-whitesur", "cursor-mcmojave", "buttons-left",
             "dock-3d", "dock-reserve-space", "dock-toggle",
             "capture-native", "capture-saveas", "capture-annotate", "clock-weekday"],
    icon="computer-symbolic",
))

register_profile(Profile(
    id="gravacao",
    title="Modo gravação de tutorial",
    subtitle="Cursor grande, ponteiro destacado com Ctrl e sem notificações na tela",
    turn_on=["big-cursor", "locate-pointer", "do-not-disturb"],
    icon="media-record-symbolic",
))

register_profile(Profile(
    id="gravacao-fim",
    title="Encerrar modo gravação",
    subtitle="Volta o cursor, o ponteiro e as notificações ao normal",
    turn_off=["big-cursor", "locate-pointer", "do-not-disturb"],
    icon="media-playback-stop-symbolic",
))


def apply_profile(profile: Profile, features: dict[str, Feature]) -> list[str]:
    """Aplica o perfil. Retorna a lista de avisos (funções puladas/erros)."""
    notes: list[str] = []
    for fid in profile.turn_on:
        f = features.get(fid)
        if not f:
            continue
        ok, why = f.availability()
        if not ok:
            notes.append(f"{f.title}: {why}")
            continue
        try:
            if not f.is_enabled():
                f.enable()
        except Exception as exc:
            notes.append(f"{f.title}: {exc}")
    for fid in profile.turn_off:
        f = features.get(fid)
        if f and f.availability()[0]:
            try:
                if f.is_enabled():
                    f.disable()
            except Exception as exc:
                notes.append(f"{f.title}: {exc}")
    return notes
