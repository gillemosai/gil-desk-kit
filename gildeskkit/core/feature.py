"""Base de todas as funções do kit.

Para criar uma função nova, veja docs/CRIAR-FUNCAO.md. Em resumo:

    from gildeskkit.core.feature import GSettingsFeature, register
    from gildeskkit.core.backend import Key

    @register
    class MinhaFuncao(GSettingsFeature):
        id = "minha-funcao"
        title = "Minha função"
        subtitle = "O que ela faz"
        category = "Produtividade"

        def targets(self):
            return [(Key("org.gnome.desktop.interface", "clock-show-seconds"), "true")]
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import ClassVar, Optional

from gildeskkit.core.backend import Backend, Key
from gildeskkit.core.keybindings import Keybindings
from gildeskkit.core.store import Config, State
from gildeskkit.core.system import Extensions, has_command, install_hint, session_type


@dataclass
class Context:
    """Tudo o que uma função precisa para trabalhar."""

    backend: Backend = field(default_factory=Backend)
    state: State = field(default_factory=State)
    config: Config = field(default_factory=Config)

    def __post_init__(self) -> None:
        self.keys = Keybindings(self.backend)
        self.extensions = Extensions(self.backend)


class Feature:
    """Uma função que pode ser ligada e desligada."""

    id: ClassVar[str] = ""
    title: ClassVar[str] = ""
    subtitle: ClassVar[str] = ""
    category: ClassVar[str] = "Outros"
    icon: ClassVar[str] = "emblem-system-symbolic"
    order: ClassVar[int] = 100
    kind: ClassVar[str] = "toggle"  # "toggle" (interruptor) ou "action" (botão)

    # Dependências: [(comando, pacote)] e schemas GSettings obrigatórios
    requires_commands: ClassVar[tuple[tuple[str, str], ...]] = ()
    requires_schemas: ClassVar[tuple[str, ...]] = ()
    # "x11" quando a função só funciona bem em sessão X11
    best_session: ClassVar[Optional[str]] = None
    # Entra no "Desligar tudo"/"Padrão de fábrica"?
    part_of_reset: ClassVar[bool] = True

    def __init__(self, ctx: Context) -> None:
        self.ctx = ctx

    # ----- atalhos para o contexto -----
    @property
    def b(self) -> Backend:
        return self.ctx.backend

    def option(self, name: str, default):
        return self.ctx.config.option(self.id, name, default)

    # ----- disponibilidade -----
    def availability(self) -> tuple[bool, str]:
        for cmd, pkg in self.requires_commands:
            if not has_command(cmd):
                return False, f"Requer “{cmd}”: {install_hint(pkg)}"
        for schema in self.requires_schemas:
            if not self.b.schema_exists(schema):
                return False, f"Não disponível neste sistema (falta {schema})."
        return self.check()

    def check(self) -> tuple[bool, str]:
        """Verificações extras de cada função. Retorne (False, motivo) se não der."""
        return True, ""

    def warning(self) -> Optional[str]:
        if self.best_session and session_type() not in (self.best_session, "desconhecida"):
            return f"Funciona melhor em sessão {self.best_session.upper()} (você está em {session_type()})."
        return None

    # ----- estado -----
    def is_enabled(self) -> bool:
        raise NotImplementedError

    def enable(self) -> None:
        raise NotImplementedError

    def disable(self) -> None:
        raise NotImplementedError

    # ----- memória dos valores originais -----
    def remember(self, name: str, value) -> None:
        self.ctx.state.remember(self.id, name, value)

    def recall(self, name: str, default=None):
        return self.ctx.state.recall(self.id, name, default)

    def remember_key(self, k: Key) -> None:
        self.remember(k.ident, self.b.get_user(k))

    def restore_key(self, k: Key) -> None:
        if self.ctx.state.has(self.id, k.ident):
            original = self.recall(k.ident)
            if original is None:
                self.b.reset(k)
            else:
                self.b.set(k, original)
        else:
            self.b.reset(k)

    def forget(self) -> None:
        self.ctx.state.forget(self.id)


class GSettingsFeature(Feature):
    """Função feita só de chaves de configuração (o caso mais comum)."""

    def targets(self) -> list[tuple[Key, str]]:
        raise NotImplementedError

    def check(self) -> tuple[bool, str]:
        if not any(self.b.available(k) for k, _ in self.targets()):
            return False, "Não disponível nesta versão do GNOME."
        return True, ""

    def is_enabled(self) -> bool:
        pairs = [(k, v) for k, v in self.targets() if self.b.available(k)]
        return bool(pairs) and all(self.b.equals(k, v) for k, v in pairs)

    def enable(self) -> None:
        for k, v in self.targets():
            if self.b.available(k):
                self.remember_key(k)
                self.b.set(k, v)

    def disable(self) -> None:
        for k, _ in self.targets():
            if self.b.available(k):
                self.restore_key(k)
        self.forget()


class Action(Feature):
    """Botão de ação única (não é interruptor)."""

    kind = "action"
    button_label: ClassVar[str] = "Executar"
    part_of_reset = False

    def run(self) -> str:
        raise NotImplementedError

    def is_enabled(self) -> bool:
        return False

    def enable(self) -> None:
        self.run()

    def disable(self) -> None:
        pass


class Slider(Feature):
    """Barra deslizante (como a do volume) para um valor numérico.

    O app mostra uma barra com o valor ao lado e um botão para voltar ao padrão.
    Quem herda diz o intervalo e como ler/gravar o valor.
    """

    kind = "slider"
    part_of_reset = False  # o "Padrão de fábrica" já devolve as chaves; não é interruptor
    minimum: ClassVar[int] = 0
    maximum: ClassVar[int] = 100
    step: ClassVar[int] = 1
    default: ClassVar[int] = 0
    unit: ClassVar[str] = ""
    marks: ClassVar[tuple[int, ...]] = ()

    def get_value(self) -> int:
        raise NotImplementedError

    def set_value(self, value: int) -> None:
        raise NotImplementedError

    def reset_value(self) -> None:
        raise NotImplementedError

    def is_enabled(self) -> bool:
        return self.get_value() != self.default

    def enable(self) -> None:
        pass

    def disable(self) -> None:
        self.reset_value()


class Choice(Feature):
    """Lista de opções (caixa de seleção) para escolher um valor entre vários.

    O app mostra uma caixa com as opções. Quem herda lista as opções e diz como
    ler/gravar a escolha. `options()` devolve [(valor, nome na tela)].
    """

    kind = "choice"
    part_of_reset = False

    def options(self) -> list[tuple[str, str]]:
        raise NotImplementedError

    def get_choice(self) -> str:
        raise NotImplementedError

    def set_choice(self, value: str) -> None:
        raise NotImplementedError

    def reset_value(self) -> None:
        raise NotImplementedError

    def is_enabled(self) -> bool:
        return False

    def enable(self) -> None:
        pass

    def disable(self) -> None:
        self.reset_value()


# ---------------- registro ----------------
REGISTRY: list[type[Feature]] = []


def register(cls: type[Feature]) -> type[Feature]:
    """Decorador: registra a função para aparecer no app e na linha de comando."""
    if not cls.id:
        raise ValueError(f"{cls.__name__} precisa de um id")
    if any(c.id == cls.id for c in REGISTRY):
        REGISTRY[:] = [c for c in REGISTRY if c.id != cls.id]  # plugin pode substituir
    REGISTRY.append(cls)
    return cls
