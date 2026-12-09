"""Carrega todas as funções: as embutidas (gildeskkit/features) e os plugins
do usuário (~/.local/share/gil-desk-kit/plugins/*.py)."""
from __future__ import annotations

import importlib
import importlib.util
import pkgutil
import sys

from gildeskkit.core import paths
from gildeskkit.core.feature import REGISTRY, Context, Feature

# Ordem das seções na tela. Categorias novas aparecem no fim, automaticamente.
CATEGORIES = [
    "Aparência",
    "Dock",
    "Capturas de tela",
    "Janelas e área de trabalho",
    "Organizador de janelas",
    "Produtividade",
    "Gravação e acessibilidade",
]

_loaded = False
plugin_errors: list[str] = []


def _load_modules() -> None:
    global _loaded
    if _loaded:
        return
    import gildeskkit.features as pkg

    for mod in pkgutil.iter_modules(pkg.__path__):
        importlib.import_module(f"{pkg.__name__}.{mod.name}")

    pdir = paths.plugins_dir()
    if pdir.is_dir():
        for f in sorted(pdir.glob("*.py")):
            name = f"gildeskkit_plugin_{f.stem}"
            try:
                spec = importlib.util.spec_from_file_location(name, f)
                module = importlib.util.module_from_spec(spec)
                sys.modules[name] = module
                spec.loader.exec_module(module)
            except Exception as exc:  # plugin com erro não derruba o app
                plugin_errors.append(f"{f.name}: {exc}")
    _loaded = True


def category_rank(cat: str) -> int:
    return CATEGORIES.index(cat) if cat in CATEGORIES else len(CATEGORIES)


def load_features(ctx: Context | None = None) -> list[Feature]:
    _load_modules()
    ctx = ctx or Context()
    feats = [cls(ctx) for cls in REGISTRY]
    feats.sort(key=lambda f: (category_rank(f.category), f.category, f.order, f.title))
    return feats


def by_id(features: list[Feature]) -> dict[str, Feature]:
    return {f.id: f for f in features}
