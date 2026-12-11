<div align="center">

<img src="data/icons/io.github.gillemosai.GilDeskKit.svg" alt="Ícone do Gil Desk Kit" width="96">

# Gil Desk Kit

**Deixe seu Linux com cara de Mac (dock 3D, tema, cursor e botões à esquerda) e capturas de tela como no Windows. Cada função liga e desliga com um clique, e um botão devolve tudo ao original.**

[![Licença: MIT](https://img.shields.io/badge/licen%C3%A7a-MIT-blue.svg)](LICENSE)
[![GNOME](https://img.shields.io/badge/GNOME-42%2B-4A86CF?logo=gnome&logoColor=white)](#-compatibilidade)
[![Zorin OS](https://img.shields.io/badge/Zorin_OS-17%20%7C%2018-15A6F0?logo=zorinos&logoColor=white)](#-compatibilidade)
[![Ubuntu](https://img.shields.io/badge/Ubuntu-22.04%2B-E95420?logo=ubuntu&logoColor=white)](#-compatibilidade)
[![Fedora](https://img.shields.io/badge/Fedora-GNOME-51A2DA?logo=fedora&logoColor=white)](#-compatibilidade)
[![Python](https://img.shields.io/badge/Python-3_·_GTK4-3776AB?logo=python&logoColor=white)](#-como-é-feito)
[![Testes](https://github.com/gillemosai/gil-desk-kit/actions/workflows/testes.yml/badge.svg)](https://github.com/gillemosai/gil-desk-kit/actions/workflows/testes.yml)
[![PRs bem-vindos](https://img.shields.io/badge/PRs-bem--vindos-brightgreen.svg)](#-criar-funções-novas)
[![Stars](https://img.shields.io/github/stars/gillemosai/gil-desk-kit?style=social)](https://github.com/gillemosai/gil-desk-kit/stargazers)

[Instalar](#-instalar) · [Funções](#-o-que-ele-faz) · [Capturas](#-capturas-de-tela) · [Dock](#-dock-fixo-ou-tela-cheia) · [Restaurar](#-voltar-ao-original) · [Compatibilidade](#-compatibilidade) · [Criar funções](#-criar-funções-novas) · [English](#-english)

© 2026 **Gil Lemos** · [gillemosai.com](https://gillemosai.com)

<img src="docs/screenshot.png" alt="Janela do Gil Desk Kit com interruptores para tema, dock 3D e capturas de tela" width="720">

</div>

---

## 🤔 O problema

Quem vem do Windows ou do Mac para o Linux quase sempre quer duas coisas: um visual bonito e as ferramentas do dia a dia funcionando do jeito que já conhece. Só que, para chegar lá, você acaba juntando comandos de vários tutoriais. Um dia o **Print Screen para de funcionar**, uma barra fica por cima da outra, as janelas cobrem o dock e ninguém lembra mais o que foi mudado.

O **Gil Desk Kit** junta tudo isso num app com **interruptores**. Cada função guarda o valor que existia antes de você ligá-la, então desligar devolve exatamente o que estava lá. E existe um botão de **padrão de fábrica** para voltar ao Zorin (ou Ubuntu, Fedora...) original.

## ✨ O que ele faz

| Seção | Função | O que muda |
|---|---|---|
| **Aparência** | Tema WhiteSur | Janelas e painel superior no estilo macOS (claro ou escuro) |
| | Ícones WhiteSur | Pastas e apps no estilo macOS |
| | Cursor McMojave | Ponteiro no estilo macOS |
| | Botões à esquerda | Fechar, minimizar e maximizar no canto esquerdo |
| **Dock** | **Desativar o Cairo-Dock por completo** | Um botão fecha o Cairo-Dock, tira do início da sessão, desliga o Super+Shift+D e o espaço reservado, e volta ao visual estilo Mac (barra em cima + dock centralizado embaixo) |
| | **Barra nativa: estilo Mac ou Windows** | Estilo Mac: barra superior do GNOME + Dash to Dock centralizado. Estilo Windows: Zorin Taskbar (barra única embaixo) |
| | **Tamanho do dock nativo** | Barra deslizante (24 a 96 px) para o Dash to Dock ou a Zorin Taskbar, o que estiver em uso, com botão para voltar ao original |
| | Dock 3D (Cairo-Dock) | Dock em plano 3D, centralizado, abrindo com a sessão. Desliga Dash to Dock e barras do Zorin para não ficar duplicado |
| | Janelas não cobrem o dock | Reserva o espaço do dock: janela maximizada para acima dele |
| | **Super+Shift+D**: dock fixo ↔ tela cheia | Alterna entre o dock fixo (janelas acima dele) e o dock oculto (janelas em tela cheia; encoste o mouse embaixo para ver o dock). Reajusta as janelas abertas, **com 1 ou mais monitores** |
| | Copiar favoritos | Leva para o dock os apps fixados no GNOME, sem duplicar |
| **Capturas** | 3 tipos, 3 atalhos | Veja [Capturas de tela](#-capturas-de-tela) |
| **Janelas** | Janelas no centro, Alt+Tab por janela, sem canto ativo, relógio com dia da semana, % da bateria | Ajustes de um clique |
| **Organizador de janelas** | **Zonas de encaixe** (estilo FancyZones do Windows e o tiling do Pop!_OS) | Divide a tela em zonas e encaixa as janelas. Segure **Ctrl** e arraste a janela: as zonas aparecem, solte numa delas. **Super + setas** move de zona em zona. Layouts prontos (Metades, Colunas, Linhas, Grade, Quatro cantos, Grade com prioridade, Foco), layouts seus salvos com nome e **um conjunto de zonas por monitor**. Usa a extensão Tiling Shell que já vem no Zorin, sem baixar nada. Veja [Organizador de janelas](#-organizador-de-janelas) |
| **Produtividade** | Não perturbe, Luz noturna, Sem animações, Toque para clicar, **Miniaturas ao abrir arquivos no navegador** (com barra de tamanho) | Ajustes de um clique. As miniaturas usam o seletor KDE (`xdg-desktop-portal-kde`) com prévia em grade ligada, para imagens e vídeos aparecerem na janela de upload sem precisar abrir o Arquivos antes |
| **Gravação** | Cursor grande, **Tamanho do cursor (barra deslizante)**, Destacar ponteiro com Ctrl, Texto maior | Ideal para quem grava tutoriais. Na barra você arrasta como no volume e o ponteiro muda na hora, de 16 a 128 px, com botão para voltar ao padrão |

**Perfis rápidos:** *Visual estilo Mac completo* (liga tudo de aparência, dock com Super+Shift+D e capturas) e *Modo gravação de tutorial* (cursor grande + ponteiro destacado + sem notificações), com um botão para encerrar o modo gravação.

## 🪟 Organizador de janelas

Liga no app (seção **Organizador de janelas**) ou com `gil-desk-kit on window-zones`.

| Quero... | Como faz |
|---|---|
| Encaixar uma janela | Segure **Ctrl**, arraste a janela e solte na zona (a tecla pode ser trocada para Alt, Super ou botão direito) |
| Mover a janela entre zonas | **Super + setas** |
| Ocupar mais de uma zona | Segure **Ctrl+Alt** ao soltar sobre duas zonas |
| Trocar o layout | Caixa **Layout das zonas** no app, o ícone no painel ou **Super+Ctrl+→ / ←** |
| Criar meu layout | Botão **Criar ou editar layouts** (editor visual) ou `gil-desk-kit zones add "Meu vídeo" "25,50,25/100"` |
| Mais ou menos folga entre janelas | Barra **Espaço entre as janelas** |

No texto de `zones add`, linhas são separadas por `/` e zonas por `,`: `30,70/100` = em cima duas zonas (30% e 70%) e embaixo uma inteira. Dá para pôr a altura da linha antes: `40:30,70/60:100`.

Em **vários monitores** cada tela tem as suas zonas; o layout escolhido vale para todas e pode ser trocado por monitor no ícone do painel.

> **Aviso:** se a chave geral de extensões do GNOME estiver desligada (como estava no Zorin do Gil), o kit liga essa chave, mas deixa ligadas só as extensões que já estavam funcionando mais o organizador. As outras (menu, efeitos...) continuam desligadas.

## 📸 Capturas de tela

| Atalho | O que acontece | Ferramenta |
|---|---|---|
| **Print** *(padrão GNOME)* | Barra do GNOME com área, janela ou tela inteira. Salva sozinha em *Imagens/Capturas de tela* e copia | Nativa do GNOME |
| **Print** *(estilo Windows 11)* | Aperta **Print Screen** e já recorta, **desenha setas, lápis, escreve, marca, borra** e copia/salva (`capture-print-annotate`) | Flameshot |
| **Ctrl+Shift+Print** | Janela clássica (área, janela ou tela) e depois **Salvar como**, para escolher pasta e nome | gnome-screenshot |
| **Super+Shift+S** | Igual à Ferramenta de Captura do Windows: seleciona e já **desenha setas, escreve, numera passos, marca e borra** antes de copiar ou salvar | Flameshot |

> Os dois modos do **Print** se alternam automaticamente: ao ligar o **Print: estilo Windows 11**, o kit libera o Print nativo do GNOME e devolve tudo ao original quando você desligar.

Se outro programa tinha "roubado" a tecla Print (acontece!), o kit tira a tecla dele, guarda e devolve quando você desligar a função. Os seus atalhos personalizados nunca são apagados.

Quer outra tecla? Edite `~/.config/gil-desk-kit/config.json`:

```json
{ "capture-annotate": { "binding": "<Super><Shift>a" } }
```

## 🔲 Dock fixo ou tela cheia

| Modo | Dock | Janelas |
|---|---|---|
| **Fixo** | Sempre visível embaixo | Param acima do dock, nunca encostam nele |
| **Tela cheia** | Escondido; aparece ao encostar o mouse na borda de baixo | Ocupam a tela inteira |

Ao trocar de modo, o kit lê da própria janela do dock **quanto espaço ele reserva e em qual monitor** (`_NET_WM_STRUT_PARTIAL`). Assim:

- janelas maximizadas no monitor do dock são remaximizadas no espaço novo;
- janelas comuns que invadiriam o dock são encurtadas até a borda dele;
- janelas no outro monitor, minimizadas ou que não encostam no dock não mudam.

Também funciona pelo terminal: `gil-desk-kit dock-toggle` (alterna), `--fixo`, `--oculto` ou `--info` (mostra monitores e a área reservada, útil para diagnóstico). Precisa de sessão X11 e dos pacotes `wmctrl` e `x11-utils`, que o instalador já coloca.

## 🚀 Instalar

```bash
git clone https://github.com/gillemosai/gil-desk-kit.git
cd gil-desk-kit
./install.sh
```

O instalador:

1. Detecta a distribuição (apt, dnf, pacman ou zypper) e instala as dependências.
2. **Salva um ponto de restauração** antes de mexer em qualquer coisa.
3. Baixa os temas WhiteSur e o cursor McMojave dos repositórios oficiais.
4. Instala o app **Gil Desk Kit** no menu de aplicativos.
5. Pergunta se você quer aplicar o visual completo agora.

Opções úteis: `--claro` (tema claro), `--sem-dock`, `--sem-temas`, `--sem-capturas`, `--sem-miniaturas`, `--nao-aplicar`, `-y`. Veja todas com `./install.sh --ajuda`.

> 💡 **Use a sessão X11 (Xorg).** O Cairo-Dock e o Flameshot funcionam muito melhor nela. Na tela de login, clique na engrenagem e escolha a opção com "Xorg". O Zorin OS já costuma usar X11.

## 🖱️ Usar

Abra **Gil Desk Kit** no menu de apps e use os interruptores. Também dá para usar pelo terminal:

```bash
gil-desk-kit list                     # o que está ligado
gil-desk-kit on buttons-left dock-3d  # liga funções
gil-desk-kit off dock-3d              # desliga
gil-desk-kit profile visual-mac       # aplica um perfil
gil-desk-kit set cursor-size 48       # tamanho do ponteiro (16 a 128)
gil-desk-kit on filepicker-thumbnails # miniaturas ao abrir arquivos no navegador
gil-desk-kit set filepicker-thumbnail-size 128  # tamanho das miniaturas (64 a 256)
gil-desk-kit on window-zones          # organizador de janelas (zonas)
gil-desk-kit zones list               # layouts (o * é o ativo)
gil-desk-kit zones use Colunas        # escolhe o layout
gil-desk-kit zones add "Meu vídeo" "25,50,25/100"   # cria um layout seu
gil-desk-kit set window-zones-gaps 8  # espaço entre janelas (0 a 24)
gil-desk-kit dock-toggle              # dock fixo <-> tela cheia
gil-desk-kit run cairo-dock-off       # desativa o Cairo-Dock e volta ao estilo Mac nativo
gil-desk-kit set native-dock-style mac  # mac (barra em cima + dock) ou windows (Zorin Taskbar)
gil-desk-kit set native-dock-size 40  # tamanho do dock nativo (24 a 96)
gil-desk-kit doctor                   # informações do sistema
```

## ↩️ Voltar ao original

São três níveis, no app (seção **Restaurar**) ou no terminal:

| Comando | O que faz |
|---|---|
| `gil-desk-kit off-all` | Desliga todas as funções do kit. Cada uma devolve o valor que existia antes |
| `gil-desk-kit restore` | Volta ao **ponto salvo na instalação** (tema, atalhos, extensões e dock) |
| `gil-desk-kit factory-reset` | **Padrão de fábrica** da distribuição: o Zorin, Ubuntu ou Fedora original |

Os pontos de restauração ficam em `~/.local/share/gil-desk-kit/snapshots/`. Para remover o app: `~/.local/share/gil-desk-kit/uninstall.sh` (pergunta como você quer deixar o sistema).

## 🧩 Compatibilidade

| Sistema | Situação |
|---|---|
| Zorin OS 17 / 18 (GNOME) | ✅ Feito e usado aqui |
| Ubuntu 22.04+ / Pop!_OS 22.04 | ✅ Mesmas peças do Zorin |
| Fedora Workstation | ✅ Pacotes via dnf |
| Debian 12+ com GNOME | ✅ Pacotes via apt |
| Arch / Manjaro com GNOME | ⚠️ Cairo-Dock vem do AUR (`yay -S cairo-dock cairo-dock-plug-ins`) |
| openSUSE com GNOME | ⚠️ Testado só na lógica; pacotes via zypper |
| KDE, XFCE, Cinnamon | ❌ Usam outro sistema de configuração |

Funções que precisam de algo ausente aparecem desativadas no app, com o comando para instalar.

## 🛠️ Criar funções novas

O projeto foi feito para crescer. Cada função é um arquivo em `gildeskkit/features/`, e a tela se monta sozinha a partir delas. Uma função simples tem cerca de 10 linhas:

```python
@register
class RelogioComSegundos(GSettingsFeature):
    id = "clock-seconds"
    title = "Segundos no relógio"
    category = "Janelas e área de trabalho"

    def targets(self):
        return [(Key("org.gnome.desktop.interface", "clock-show-seconds"), "true")]
```

Também dá para colocar funções só suas em `~/.local/share/gil-desk-kit/plugins/`, sem mexer no código. Guia completo: **[docs/CRIAR-FUNCAO.md](docs/CRIAR-FUNCAO.md)**.

## 🔧 Como é feito

```
gildeskkit/
├── core/          backend GSettings/dconf, estado salvo, atalhos, Cairo-Dock, perfis, restauração
├── features/      uma classe por função (carregadas automaticamente)
├── ui/app.py      janela GTK4 + libadwaita, montada a partir das funções
└── cli.py         linha de comando
install.sh / uninstall.sh   instalação multi-distro
tests/             testes com GSettings em memória (não mexem no seu sistema)
```

Rodar os testes: `python3 -m pytest -q`

## 🙏 Créditos

- [WhiteSur GTK theme](https://github.com/vinceliuice/WhiteSur-gtk-theme), [WhiteSur icon theme](https://github.com/vinceliuice/WhiteSur-icon-theme) e [McMojave cursors](https://github.com/vinceliuice/McMojave-cursors), de **vinceliuice**
- [Cairo-Dock](https://github.com/Cairo-Dock/cairo-dock-core)
- [Flameshot](https://github.com/flameshot-org/flameshot)

Este projeto não tem relação com a Apple. "Mac" e "macOS" são marcas da Apple Inc., citadas só para descrever o estilo visual.

## 🎁 Bônus: cursores personalizados

Gostou de personalizar o Linux? Conheça também os **[temas de cursor do gillemosai](https://github.com/gillemosai/gillemosai-cursor-themes)**: Base (DeltaOrange), Galaxy, Hologram, Ninja e Pixel8, para Linux e Windows, com tamanhos grandes, ótimos para gravar tutoriais. Depois de instalar, faça o interruptor de cursor do kit usar o seu tema favorito pelo `config.json`:

```json
{ "cursor-mcmojave": { "name": "Gillemosai_Cursor_base" } }
```

## 🌎 English

**Gil Desk Kit** gives GNOME-based Linux (Zorin OS, Ubuntu, Fedora, Debian) a macOS-like look (WhiteSur theme, McMojave cursor, left-side window buttons and a 3D Cairo-Dock that windows don't cover) a **Super+Shift+D** toggle between a fixed dock and full-screen windows that re-fits open windows on one or more monitors, a **window zone organizer** (FancyZones-style: hold Ctrl and drag a window onto a zone, Super+arrows to move between zones, ready-made and custom layouts, one layout set per monitor, powered by the Tiling Shell extension that ships with Zorin OS), plus **browser file-picker thumbnails** (routes `FileChooser` to `xdg-desktop-portal-kde` with inline grid previews and adjustable thumbnail size so images and videos preview on demand without opening Files first), a one-click **switch back from Cairo-Dock to a native macOS-style layout** (GNOME top bar + centered Dash to Dock, or the Windows-style Zorin Taskbar) with a **native dock size slider** (24 to 96 px, every monitor), plus three screenshot shortcuts: **Print** (native GNOME), **Ctrl+Shift+Print** (save-as dialog) and **Super+Shift+S** (annotate like the Windows Snipping Tool, via Flameshot). Every feature is a reversible toggle in a GTK4/libadwaita app, with three restore levels: turn everything off, restore the install snapshot, or reset to the distro's factory defaults. Install with `./install.sh`. New features are small Python classes; see [docs/CRIAR-FUNCAO.md](docs/CRIAR-FUNCAO.md).

---

<div align="center">

### Feito por Gil Lemos

Eu traduzo tecnologia e inteligência artificial em soluções práticas: automações, apps e ferramentas para quem quer usar tecnologia sem complicação.

**Conheça meus outros projetos ou fale comigo sobre o seu:**

[![gillemosai.com](https://img.shields.io/badge/🌐_gillemosai.com-Conheça_meus_projetos-6C3BFF?style=for-the-badge)](https://gillemosai.com)

Se este projeto te ajudou, deixe uma ⭐: isso ajuda outras pessoas a encontrá-lo.

</div>
