#!/usr/bin/env bash
# =============================================================================
#  Gil Desk Kit — instalador
#  Visual estilo macOS, dock 3D e capturas de tela no Linux com GNOME.
#  https://github.com/gillemosai/gil-desk-kit
#
#  Uso:  ./install.sh [opções]
#    --sem-temas       não baixa WhiteSur (tema/ícones) nem o cursor McMojave
#    --sem-dock        não instala o Cairo-Dock
#    --sem-capturas    não instala gnome-screenshot e Flameshot
#    --sem-miniaturas  não instala o portal KDE para miniaturas na janela de abrir arquivos
#    --claro           usa o tema claro (WhiteSur-Light) em vez do escuro
#    --aplicar         aplica o visual completo no fim, sem perguntar
#    --nao-aplicar     só instala; você liga as funções pelo app depois
#    -y, --sim         responde "sim" a todas as perguntas
#    -h, --ajuda       mostra esta ajuda
# =============================================================================
set -euo pipefail

KIT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
APP_HOME="$DATA_HOME/gil-desk-kit"
BIN_DIR="$HOME/.local/bin"
SRC_CACHE="${XDG_CACHE_HOME:-$HOME/.cache}/gil-desk-kit/src"
APP_ID="io.github.gillemosai.GilDeskKit"

WITH_THEMES=1
WITH_DOCK=1
WITH_CAPTURE=1
WITH_FILEPICKER=1
APPLY=""
ASSUME_YES=0
VARIANT="Dark"

# ---------- mensagens ----------
c_blue=$'\e[1;34m'; c_green=$'\e[1;32m'; c_yellow=$'\e[1;33m'; c_red=$'\e[1;31m'; c_off=$'\e[0m'
info() { printf '%s==>%s %s\n' "$c_blue" "$c_off" "$*"; }
ok()   { printf '%s ✓ %s %s\n' "$c_green" "$c_off" "$*"; }
warn() { printf '%s ! %s %s\n' "$c_yellow" "$c_off" "$*"; }
fail() { printf '%s ✗ %s %s\n' "$c_red" "$c_off" "$*" >&2; exit 1; }

ask() {  # ask "pergunta" padrão(S|N)
    local q="$1" def="${2:-S}" ans
    if [ "$ASSUME_YES" = 1 ]; then return 0; fi
    if [ "$def" = S ]; then read -r -p "$q [S/n] " ans || ans=""; [ -z "$ans" ] && return 0
    else read -r -p "$q [s/N] " ans || ans=""; [ -z "$ans" ] && return 1; fi
    case "${ans,,}" in s|sim|y|yes) return 0 ;; *) return 1 ;; esac
}

usage() { sed -n '2,17p' "$0" | sed 's/^# \{0,1\}//'; exit 0; }

while [ $# -gt 0 ]; do
    case "$1" in
        --sem-temas) WITH_THEMES=0 ;;
        --sem-dock) WITH_DOCK=0 ;;
        --sem-capturas) WITH_CAPTURE=0 ;;
        --sem-miniaturas) WITH_FILEPICKER=0 ;;
        --claro) VARIANT="Light" ;;
        --aplicar) APPLY=1 ;;
        --nao-aplicar) APPLY=0 ;;
        -y|--sim) ASSUME_YES=1 ;;
        -h|--ajuda|--help) usage ;;
        *) fail "Opção desconhecida: $1 (veja ./install.sh --ajuda)" ;;
    esac
    shift
done

[ "$(id -u)" -eq 0 ] && fail "Não rode como root (sem sudo). O script pede a senha só quando precisar."

# ---------- ambiente ----------
info "Gil Desk Kit — verificando o sistema"
# shellcheck disable=SC1091
. /etc/os-release 2>/dev/null || true
echo "    Distribuição: ${PRETTY_NAME:-desconhecida}"
echo "    Sessão: ${XDG_SESSION_TYPE:-?}  |  Área de trabalho: ${XDG_CURRENT_DESKTOP:-?}"

if ! printf '%s' "${XDG_CURRENT_DESKTOP:-}" | grep -qiE 'gnome|zorin|ubuntu|pop'; then
    warn "Este kit foi feito para o GNOME. Em outro ambiente várias funções não vão aparecer."
    ask "Continuar mesmo assim?" N || exit 1
fi
if [ "${XDG_SESSION_TYPE:-}" = "wayland" ]; then
    warn "Sessão Wayland: o Cairo-Dock e o Flameshot funcionam melhor em X11."
    warn "Na tela de login, clique na engrenagem e escolha a sessão com 'Xorg'."
fi

if command -v apt-get >/dev/null; then PM=apt
elif command -v dnf >/dev/null; then PM=dnf
elif command -v pacman >/dev/null; then PM=pacman
elif command -v zypper >/dev/null; then PM=zypper
else PM=""; warn "Gerenciador de pacotes não reconhecido: instale as dependências manualmente (README)."; fi

# ---------- pacotes por distribuição ----------
BASE=(); THEME=(); DOCK=(); CAPTURE=(); FILEPICKER=(); EXT=()
case "$PM" in
    apt)
        BASE=(python3-gi gir1.2-gtk-4.0 gir1.2-adw-1 dconf-cli git)
        THEME=(sassc libglib2.0-dev-bin libxml2-utils)
        DOCK=(cairo-dock cairo-dock-plug-ins wmctrl x11-utils)
        CAPTURE=(gnome-screenshot flameshot)
        FILEPICKER=(xdg-desktop-portal-kde kio-extras ffmpegthumbs qt5-image-formats-plugins)
        EXT=(gnome-shell-extensions) ;;
    dnf)
        BASE=(python3-gobject gtk4 libadwaita dconf git)
        THEME=(sassc glib2-devel libxml2)
        DOCK=(cairo-dock cairo-dock-plug-ins wmctrl xprop xwininfo)
        CAPTURE=(gnome-screenshot flameshot)
        FILEPICKER=(xdg-desktop-portal-kde kio-extras ffmpegthumbs qt6-qtimageformats)
        EXT=(gnome-shell-extension-user-theme) ;;
    pacman)
        BASE=(python-gobject gtk4 libadwaita dconf git)
        THEME=(sassc glib2 libxml2)
        DOCK=(wmctrl xorg-xprop xorg-xwininfo)  # o Cairo-Dock fica no AUR
        CAPTURE=(gnome-screenshot flameshot)
        FILEPICKER=(xdg-desktop-portal-kde kio-extras ffmpegthumbs qt6-imageformats)
        EXT=(gnome-shell-extensions) ;;
    zypper)
        BASE=(python3-gobject typelib-1_0-Gtk-4_0 typelib-1_0-Adw-1 dconf git)
        THEME=(sassc glib2-tools libxml2-tools)
        DOCK=(cairo-dock wmctrl xprop xwininfo)
        CAPTURE=(gnome-screenshot flameshot)
        FILEPICKER=(xdg-desktop-portal-kde kio-extras ffmpegthumbs qt6-imageformats)
        EXT=(gnome-shell-extension-user-theme) ;;
esac

pm_install() {  # instala o que der; pacote que falhar vira aviso
    [ $# -eq 0 ] && return 0
    [ -z "$PM" ] && return 0
    local cmd
    case "$PM" in
        apt) cmd=(sudo apt-get install -y) ;;
        dnf) cmd=(sudo dnf install -y) ;;
        pacman) cmd=(sudo pacman -S --needed --noconfirm) ;;
        zypper) cmd=(sudo zypper --non-interactive install) ;;
    esac
    if ! "${cmd[@]}" "$@"; then
        warn "Alguns pacotes falharam; tentando um por um..."
        local p
        for p in "$@"; do "${cmd[@]}" "$p" || warn "Não foi possível instalar: $p"; done
    fi
}

PKGS=("${BASE[@]}")
[ "$WITH_THEMES" = 1 ] && PKGS+=("${THEME[@]}" "${EXT[@]}")
[ "$WITH_DOCK" = 1 ] && PKGS+=("${DOCK[@]}")
[ "$WITH_CAPTURE" = 1 ] && PKGS+=("${CAPTURE[@]}")
[ "$WITH_FILEPICKER" = 1 ] && PKGS+=("${FILEPICKER[@]}")

info "Instalando dependências (${PKGS[*]:-nenhuma})"
if [ "$PM" = apt ]; then sudo apt-get update -qq || warn "apt update falhou; seguindo assim mesmo"; fi
pm_install "${PKGS[@]}"
if [ "$PM" = pacman ] && [ "$WITH_DOCK" = 1 ] && ! command -v cairo-dock >/dev/null; then
    warn "Arch: instale o Cairo-Dock pelo AUR (ex.: yay -S cairo-dock cairo-dock-plug-ins)."
fi

# Python do sistema com GTK4 + libadwaita
PY=""
for cand in /usr/bin/python3 python3 /usr/bin/python3.[0-9]*; do
    case "$cand" in *-config) continue ;; esac
    command -v "$cand" >/dev/null 2>&1 || continue
    if "$cand" -c "import gi; gi.require_version('Gtk','4.0'); gi.require_version('Adw','1')" 2>/dev/null; then
        PY="$(command -v "$cand")"; break
    fi
done
[ -z "$PY" ] && fail "Não encontrei Python com GTK4 + libadwaita. Instale: ${BASE[*]:-python3-gi gir1.2-adw-1}"
ok "Python com GTK4/libadwaita: $PY"

# ---------- ponto de restauração (antes de mexer em qualquer coisa) ----------
if [ ! -f "$APP_HOME/snapshots/instalacao.json" ]; then
    info "Salvando ponto de restauração da instalação"
    PYTHONPATH="$KIT_DIR" "$PY" -m gildeskkit snapshot --label instalacao
else
    ok "Ponto de restauração da instalação já existe (mantido)"
fi

# ---------- temas ----------
export TERM="${TERM:-xterm}"  # o instalador do WhiteSur precisa de TERM definido
fetch() {  # fetch usuario/repo -> pasta no cache
    local repo="$1" dir="$SRC_CACHE/${1#*/}"
    mkdir -p "$SRC_CACHE"
    if [ -d "$dir/.git" ]; then
        git -C "$dir" pull -q --ff-only || warn "Não atualizei $repo (uso a cópia que já existe)"
    else
        git clone -q --depth 1 "https://github.com/$repo.git" "$dir"
    fi
    printf '%s' "$dir"
}

has_theme() { [ -d "$HOME/.themes/$1" ] || [ -d "$DATA_HOME/themes/$1" ] || [ -d "/usr/share/themes/$1" ]; }
has_icons() { [ -d "$HOME/.icons/$1" ] || [ -d "$DATA_HOME/icons/$1" ] || [ -d "/usr/share/icons/$1" ]; }

if [ "$WITH_THEMES" = 1 ]; then
    if has_theme "WhiteSur-$VARIANT"; then ok "Tema WhiteSur já instalado"
    else
        info "Baixando e instalando o tema WhiteSur (claro e escuro)"
        d="$(fetch vinceliuice/WhiteSur-gtk-theme)"
        (cd "$d" && ./install.sh -c dark -c light) || warn "O instalador do WhiteSur reclamou de algo (veja acima)"
    fi
    if has_icons "WhiteSur-dark"; then ok "Ícones WhiteSur já instalados"
    else
        info "Instalando os ícones WhiteSur"
        d="$(fetch vinceliuice/WhiteSur-icon-theme)"
        (cd "$d" && ./install.sh -t default) || warn "Falha nos ícones WhiteSur"
    fi
    if has_icons "McMojave-cursors"; then ok "Cursor McMojave já instalado"
    else
        info "Instalando o cursor McMojave"
        d="$(fetch vinceliuice/McMojave-cursors)"
        (cd "$d" && ./install.sh) || warn "Falha no cursor McMojave"
    fi
fi

# ---------- app ----------
info "Instalando o app Gil Desk Kit"
mkdir -p "$APP_HOME/app" "$BIN_DIR" "$DATA_HOME/applications" "$DATA_HOME/icons/hicolor/scalable/apps"
rm -rf "$APP_HOME/app/gildeskkit"
cp -r "$KIT_DIR/gildeskkit" "$APP_HOME/app/"
find "$APP_HOME/app" -name '__pycache__' -type d -prune -exec rm -rf {} +
cp "$KIT_DIR/uninstall.sh" "$APP_HOME/uninstall.sh"
chmod +x "$APP_HOME/uninstall.sh"

cat > "$BIN_DIR/gil-desk-kit" <<EOF
#!/bin/sh
# Gil Desk Kit — inicializador (gerado pelo install.sh)
PYTHONPATH="$APP_HOME/app\${PYTHONPATH:+:\$PYTHONPATH}" exec "$PY" -m gildeskkit "\$@"
EOF
chmod +x "$BIN_DIR/gil-desk-kit"

sed "s|^Exec=.*|Exec=$BIN_DIR/gil-desk-kit|" "$KIT_DIR/data/$APP_ID.desktop" > "$DATA_HOME/applications/$APP_ID.desktop"
cp "$KIT_DIR/data/icons/$APP_ID.svg" "$DATA_HOME/icons/hicolor/scalable/apps/"
gtk-update-icon-cache -q -t "$DATA_HOME/icons/hicolor" 2>/dev/null || true
update-desktop-database -q "$DATA_HOME/applications" 2>/dev/null || true

# preferência de variante clara/escura
if [ "$VARIANT" = "Light" ]; then
    mkdir -p "${XDG_CONFIG_HOME:-$HOME/.config}/gil-desk-kit"
    cfg="${XDG_CONFIG_HOME:-$HOME/.config}/gil-desk-kit/config.json"
    [ -f "$cfg" ] || printf '{\n  "theme-whitesur": {"variant": "Light"},\n  "icons-whitesur": {"name": "WhiteSur-light"}\n}\n' > "$cfg"
fi
ok "App instalado (procure por 'Gil Desk Kit' nos aplicativos)"

case ":$PATH:" in *":$BIN_DIR:"*) ;; *) warn "$BIN_DIR não está no PATH: no terminal use $BIN_DIR/gil-desk-kit" ;; esac

# ---------- aplicar ----------
if [ -z "$APPLY" ]; then
    if ask "Aplicar agora o visual estilo Mac completo (tema, dock 3D e as 3 capturas)?" S; then APPLY=1; else APPLY=0; fi
fi
if [ "$APPLY" = 1 ]; then
    info "Aplicando o perfil 'Visual estilo Mac completo'"
    "$BIN_DIR/gil-desk-kit" profile visual-mac || warn "Algumas funções não foram aplicadas (veja acima)"
fi

echo
ok "Pronto!"
cat <<EOF
    • Abra o app 'Gil Desk Kit' para ligar/desligar cada função.
    • Atalhos de captura:  Print | Ctrl+Shift+Print (Salvar como) | Super+Shift+S (desenhar)
    • Dock: Super+Shift+D alterna entre fixo (janelas acima dele) e tela cheia
    • Arrependeu? No app, seção 'Restaurar', ou no terminal:
        gil-desk-kit off-all          (desliga tudo do kit)
        gil-desk-kit restore          (volta ao ponto da instalação)
        gil-desk-kit factory-reset    (padrão de fábrica da distribuição)
    • Se o tema do painel não mudar na hora, saia e entre de novo na sessão.
EOF
