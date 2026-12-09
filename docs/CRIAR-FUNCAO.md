# Como criar uma função nova

O Gil Desk Kit foi feito para crescer. Cada função é uma pequena classe Python,
e a tela do app é montada sozinha a partir delas: criou a função, ela já aparece
com interruptor, entra na linha de comando e participa do "Desligar tudo".

## Onde colocar

| Local | Quando usar |
|---|---|
| `gildeskkit/features/<arquivo>.py` | Função que vai fazer parte do projeto (entra no GitHub) |
| `~/.local/share/gil-desk-kit/plugins/<arquivo>.py` | Função só sua, sem mexer no código do kit |

Todo arquivo `.py` dessas pastas é carregado automaticamente. Plugin com erro não
derruba o app: ele aparece como aviso no topo da janela.

## 1. Função de configuração (o caso mais comum)

Se a função só muda chaves do GNOME, herde de `GSettingsFeature` e diga quais
chaves e valores ela usa. Ligar, desligar, guardar o valor original e restaurar
já vêm prontos.

```python
from gildeskkit.core.backend import Key
from gildeskkit.core.feature import GSettingsFeature, register


@register
class RelogioComSegundos(GSettingsFeature):
    id = "clock-seconds"                  # único, sem espaços
    title = "Segundos no relógio"
    subtitle = "Mostra os segundos no painel superior"
    category = "Janelas e área de trabalho"  # categoria nova = seção nova
    icon = "preferences-system-time-symbolic"
    order = 60                            # posição dentro da seção

    def targets(self):
        return [(Key("org.gnome.desktop.interface", "clock-show-seconds"), "true")]
```

Os valores usam o formato de texto do GVariant: `"true"`, `"48"`, `"'texto'"`,
`"['Print']"`, `"@as []"` (lista vazia).

Para descobrir chaves: `gsettings list-recursively | grep palavra` ou o app
**dconf Editor**.

## 2. Função com lógica própria

Herde de `Feature` e implemente `is_enabled`, `enable` e `disable`. Use
`remember(...)` antes de mudar algo e `recall(...)` para devolver o valor
original ao desligar.

```python
from gildeskkit.core.feature import Feature, register


@register
class MinhaFuncao(Feature):
    id = "minha-funcao"
    title = "Minha função"
    subtitle = "Faz algo legal"
    category = "Produtividade"
    requires_commands = (("meu-programa", "nome-do-pacote"),)  # some se faltar
    best_session = "x11"                                       # aviso no Wayland

    def is_enabled(self) -> bool:
        ...

    def enable(self) -> None:
        self.remember("valor-antigo", ler_valor_atual())
        aplicar_novo_valor()

    def disable(self) -> None:
        aplicar(self.recall("valor-antigo"))
        self.forget()
```

## 3. Botão de ação (não é interruptor)

```python
from gildeskkit.core.feature import Action, register


@register
class LimparCapturas(Action):
    id = "clean-screenshots"
    title = "Arquivar capturas antigas"
    subtitle = "Move capturas com mais de 30 dias para uma subpasta"
    category = "Capturas de tela"
    button_label = "Arquivar"

    def run(self) -> str:
        ...
        return "12 capturas arquivadas"   # aparece como aviso no app
```

### Barra deslizante

Para um valor numérico (tamanho, intensidade), herde de `Slider`. O app mostra uma barra como a do
volume, com o valor ao lado e um botão para voltar ao padrão. Exemplo pronto: `CursorSize` em
`features/extras.py`. Pelo terminal: `gil-desk-kit set <id> <valor>`.

```python
from gildeskkit.core.feature import Slider, register

@register
class MinhaBarra(Slider):
    id = "minha-barra"
    title = "Minha barra"
    category = "Produtividade"
    minimum, maximum, step, default = 0, 100, 5, 50

    def get_value(self) -> int: ...
    def set_value(self, value: int) -> None: ...   # use self.remember_key(...) antes de mudar
    def reset_value(self) -> None: ...             # use self.restore_key(...) e self.forget()
```

### Lista de opções

Para escolher um valor entre vários (um layout, uma tecla), herde de `Choice`. O app mostra uma caixa de
seleção com um botão para voltar ao padrão. Exemplos prontos: `ZonesLayout` e `ZonesActivationKey` em
`features/tiling.py`. Pelo terminal: `gil-desk-kit set <id> <valor>`.

```python
from gildeskkit.core.feature import Choice, register

@register
class MinhaLista(Choice):
    id = "minha-lista"
    title = "Minha lista"
    category = "Produtividade"

    def options(self):            # [(valor, nome na tela), ...]
        return [("a", "Opção A"), ("b", "Opção B")]
    def get_choice(self) -> str: ...
    def set_choice(self, value: str) -> None: ...  # use self.remember_key(...) antes de mudar
    def reset_value(self) -> None: ...             # use self.restore_key(...) e self.forget()
```

### Função que depende de uma extensão do GNOME Shell

Veja `features/tiling.py` (organizador de janelas): `self.ctx.extensions` liga e desliga extensões, e
`requires_schemas` esconde a função se a extensão não estiver instalada. Cuidado com a chave geral
`disable-user-extensions`: se ela estiver ligada, ligar uma extensão acorda todas as outras da lista.

## 4. Atalho de teclado

Herde de `CustomShortcutFeature` (`gildeskkit/core/shortcuts.py`) e informe a tecla e o comando:

```python
from gildeskkit.core.feature import register
from gildeskkit.core.shortcuts import CustomShortcutFeature


@register
class AbrirTerminal(CustomShortcutFeature):
    id = "terminal-shortcut"
    title = "Super+Enter: abrir o terminal"
    category = "Produtividade"
    slug = "terminal"                       # vira gildeskkit-terminal no dconf
    shortcut_name = "Abrir terminal (Gil Desk Kit)"
    default_binding = "<Super>Return"
    command = "gnome-terminal"
```

Exemplos prontos: `features/capture.py` e o `dock-toggle` em `features/dock.py`. Os atalhos do kit ficam com o
prefixo `gildeskkit-` e nunca apagam atalhos do usuário: se a tecla já estiver
em uso, ela é guardada e devolvida ao desligar.

## 5. Opções configuráveis

Use `self.option("nome", padrão)`. O usuário pode mudar em
`~/.config/gil-desk-kit/config.json`, sem editar código:

```json
{
  "capture-annotate": {"binding": "<Super><Shift>a"},
  "big-cursor": {"size": 64},
  "theme-whitesur": {"variant": "Light"}
}
```

## 6. Perfil novo

```python
from gildeskkit.core.profiles import Profile, register_profile

register_profile(Profile(
    id="apresentacao",
    title="Modo apresentação",
    subtitle="Texto maior e sem notificações",
    turn_on=["larger-text", "do-not-disturb"],
))
```

## 7. Testar

```bash
python3 -m pytest -q          # roda com GSettings em memória, não mexe no seu sistema
python3 -m gildeskkit list    # vê sua função na lista
python3 -m gildeskkit on clock-seconds
python3 -m gildeskkit off clock-seconds
```

Se a função mexe em algo que o "Padrão de fábrica" deve resetar, adicione a chave
em `FACTORY_KEYS` (`gildeskkit/core/restore.py`).
