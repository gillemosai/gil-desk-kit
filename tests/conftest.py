"""Os testes rodam com GSettings em memória (não mexem no seu sistema)."""
import os
import sys
from pathlib import Path

os.environ["GSETTINGS_BACKEND"] = "memory"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest  # noqa: E402


@pytest.fixture
def ctx(tmp_path, monkeypatch):
    for var, sub in (("XDG_CONFIG_HOME", "config"), ("XDG_DATA_HOME", "data"),
                     ("XDG_STATE_HOME", "state")):
        monkeypatch.setenv(var, str(tmp_path / sub))
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path))

    from gildeskkit.core.backend import Backend
    from gildeskkit.core.feature import Context
    from gildeskkit.core.store import Config, State

    fake_dconf: dict[str, str] = {}
    fake_dumps: dict[str, str] = {}
    b = Backend()
    b.dconf_available = lambda: True
    b.dconf_read = lambda p: fake_dconf.get(p)
    b.dconf_write = lambda p, v: fake_dconf.__setitem__(p, v)
    b.dconf_reset = lambda p: fake_dconf.pop(p, None)
    b.dconf_dump = lambda d: fake_dumps.get(d, "")
    b.dconf_load = lambda d, content: fake_dumps.__setitem__(d, content)
    b.fake_dconf = fake_dconf
    c = Context(backend=b, state=State(tmp_path / "state.json"), config=Config(tmp_path / "cfg.json"))
    yield c
    # memória do GSettings é por processo: devolve tudo ao padrão
    for (schema, path), s in b._cache.items():
        for key in s.props.settings_schema.list_keys():
            s.reset(key)
