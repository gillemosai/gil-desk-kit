"""Estado salvo (valores originais) e configuração do usuário."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from gildeskkit.core import paths

_MISSING = object()


class JsonFile:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.data: dict[str, Any] = {}
        self.load()

    def load(self) -> None:
        try:
            self.data = json.loads(self.path.read_text(encoding="utf-8"))
        except (FileNotFoundError, json.JSONDecodeError):
            self.data = {}

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.data, indent=2, ensure_ascii=False), encoding="utf-8")
        tmp.replace(self.path)


class State(JsonFile):
    """Guarda, por função, os valores que existiam ANTES de ela ser ligada.

    Estrutura: {"features": {"<id>": {"<chave>": <valor original ou null>}}}
    `null` significa "estava no padrão da distribuição" (restaurar = reset).
    """

    def __init__(self, path: Path | None = None) -> None:
        super().__init__(path or paths.kit_state_file())

    def _bucket(self, feature_id: str) -> dict[str, Any]:
        return self.data.setdefault("features", {}).setdefault(feature_id, {})

    def remember(self, feature_id: str, name: str, value: Any) -> None:
        """Salva o original só na primeira vez (não sobrescreve)."""
        bucket = self._bucket(feature_id)
        if name not in bucket:
            bucket[name] = value
            self.save()

    def recall(self, feature_id: str, name: str, default: Any = _MISSING) -> Any:
        bucket = self.data.get("features", {}).get(feature_id, {})
        if name in bucket:
            return bucket[name]
        if default is _MISSING:
            raise KeyError(name)
        return default

    def has(self, feature_id: str, name: str) -> bool:
        return name in self.data.get("features", {}).get(feature_id, {})

    def items(self, feature_id: str) -> dict[str, Any]:
        return dict(self.data.get("features", {}).get(feature_id, {}))

    def forget(self, feature_id: str) -> None:
        self.data.get("features", {}).pop(feature_id, None)
        self.save()


class Config(JsonFile):
    """Preferências opcionais em ~/.config/gil-desk-kit/config.json.

    Exemplo:
        {"capture-annotate": {"binding": "<Super><Shift>a"},
         "big-cursor": {"size": 64}}
    """

    def __init__(self, path: Path | None = None) -> None:
        super().__init__(path or paths.kit_config_file())

    def option(self, feature_id: str, name: str, default: Any) -> Any:
        return self.data.get(feature_id, {}).get(name, default)
