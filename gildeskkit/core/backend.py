"""Acesso às configurações do GNOME (GSettings e dconf).

Todos os valores trafegam como *texto GVariant* (ex.: "'WhiteSur-Dark'",
"['Print']", "true", "48"). Assim fica fácil guardar o valor original em JSON
e restaurá-lo depois, sem perder o tipo.
"""
from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass
from typing import Optional

import gi

gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib  # noqa: E402

MEDIA_KEYS = "org.gnome.settings-daemon.plugins.media-keys"
CUSTOM_KB_SCHEMA = MEDIA_KEYS + ".custom-keybinding"


@dataclass(frozen=True)
class Key:
    """Uma chave de configuração.

    - Com ``schema`` + ``key``: usa GSettings (opcionalmente relocável com ``path``).
    - Só com ``dconf_path``: usa o dconf direto (útil para extensões, cujo schema
      não fica no diretório global).
    """

    schema: Optional[str] = None
    key: Optional[str] = None
    path: Optional[str] = None
    dconf_path: Optional[str] = None

    @property
    def ident(self) -> str:
        if self.dconf_path:
            return "dconf:" + self.dconf_path
        base = f"{self.schema}:{self.key}"
        return base + (f"@{self.path}" if self.path else "")


class Backend:
    """Camada fina sobre Gio.Settings e o comando `dconf`.

    Os testes trocam `dconf_*` por versões em memória.
    """

    def __init__(self) -> None:
        self._cache: dict[tuple, Gio.Settings] = {}

    # ---------- schemas ----------
    def schema_exists(self, schema: str) -> bool:
        src = Gio.SettingsSchemaSource.get_default()
        return bool(src and src.lookup(schema, True))

    def key_exists(self, schema: str, key: str) -> bool:
        src = Gio.SettingsSchemaSource.get_default()
        sch = src.lookup(schema, True) if src else None
        return bool(sch and sch.has_key(key))

    def settings(self, schema: str, path: Optional[str] = None) -> Gio.Settings:
        cache_key = (schema, path)
        if cache_key not in self._cache:
            if path:
                self._cache[cache_key] = Gio.Settings.new_with_path(schema, path)
            else:
                self._cache[cache_key] = Gio.Settings.new(schema)
        return self._cache[cache_key]

    def _type_of(self, k: Key) -> GLib.VariantType:
        src = Gio.SettingsSchemaSource.get_default()
        return src.lookup(k.schema, True).get_key(k.key).get_value_type()

    # ---------- leitura / escrita genérica ----------
    def available(self, k: Key) -> bool:
        if k.dconf_path:
            return self.dconf_available()
        return self.key_exists(k.schema, k.key)

    def get(self, k: Key) -> Optional[str]:
        """Valor efetivo atual (texto GVariant). None se indisponível/vazio no dconf."""
        if k.dconf_path:
            return self.dconf_read(k.dconf_path)
        return self.settings(k.schema, k.path).get_value(k.key).print_(True)

    def get_user(self, k: Key) -> Optional[str]:
        """Valor definido pelo usuário (None = está no padrão da distribuição)."""
        if k.dconf_path:
            return self.dconf_read(k.dconf_path)
        v = self.settings(k.schema, k.path).get_user_value(k.key)
        return v.print_(True) if v is not None else None

    def set(self, k: Key, text: str) -> None:
        if k.dconf_path:
            self.dconf_write(k.dconf_path, text)
            return
        s = self.settings(k.schema, k.path)
        s.set_value(k.key, GLib.Variant.parse(self._type_of(k), text, None, None))
        Gio.Settings.sync()

    def reset(self, k: Key) -> None:
        if k.dconf_path:
            self.dconf_reset(k.dconf_path)
            return
        self.settings(k.schema, k.path).reset(k.key)
        Gio.Settings.sync()

    def equals(self, k: Key, text: str) -> bool:
        cur = self.get(k)
        if cur is None:
            return False
        if k.dconf_path:
            try:
                return GLib.Variant.parse(None, cur, None, None).equal(
                    GLib.Variant.parse(None, text, None, None))
            except GLib.Error:
                return cur.strip() == text.strip()
        t = self._type_of(k)
        return GLib.Variant.parse(t, cur, None, None).equal(GLib.Variant.parse(t, text, None, None))

    # listas de strings (as)
    def get_strv(self, schema: str, key: str, path: Optional[str] = None) -> list[str]:
        return list(self.settings(schema, path).get_strv(key))

    def set_strv(self, schema: str, key: str, values: list[str], path: Optional[str] = None) -> None:
        self.settings(schema, path).set_strv(key, values)
        Gio.Settings.sync()

    # ---------- dconf ----------
    def dconf_available(self) -> bool:
        return shutil.which("dconf") is not None

    def dconf_read(self, path: str) -> Optional[str]:
        if not self.dconf_available():
            return None
        out = subprocess.run(["dconf", "read", path], capture_output=True, text=True)
        val = out.stdout.strip()
        return val or None

    def dconf_write(self, path: str, text: str) -> None:
        subprocess.run(["dconf", "write", path, text], check=True)

    def dconf_reset(self, path: str) -> None:
        subprocess.run(["dconf", "reset", path], check=False)

    def dconf_dump(self, dir_path: str) -> str:
        out = subprocess.run(["dconf", "dump", dir_path], capture_output=True, text=True)
        return out.stdout

    def dconf_load(self, dir_path: str, content: str) -> None:
        subprocess.run(["dconf", "reset", "-f", dir_path], check=False)
        if content.strip():
            subprocess.run(["dconf", "load", dir_path], input=content, text=True, check=True)
