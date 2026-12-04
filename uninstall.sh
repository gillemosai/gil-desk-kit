#!/usr/bin/env bash
# =============================================================================
#  Gil Desk Kit — desinstalador
#  Uso: ./uninstall.sh [--remover-temas] [-y]
#    --remover-temas   apaga também WhiteSur e McMojave da sua pasta pessoal
#    -y, --sim         responde "sim" às perguntas
# =============================================================================
set -euo pipefail

DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
APP_HOME="$DATA_HOME/gil-desk-kit"
BIN="$HOME/.local/bin/gil-desk-kit"
APP_ID="io.github.gillemosai.GilDeskKit"
REMOVE_THEMES=0
ASSUME_YES=0

for a in "$@"; do
    case "$a" in
        --remover-temas) REMOVE_THEMES=1 ;;
        -y|--sim) ASSUME_YES=1 ;;
        -h|--ajuda|--help) sed -n '2,7p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
        *) echo "Opção desconhecida: $a"; exit 1 ;;
    esac
done

ask() {
    local ans
    [ "$ASSUME_YES" = 1 ] && return 0
    read -r -p "$1 [S/n] " ans || ans=""
    case "${ans,,}" in ""|s|sim|y|yes) return 0 ;; *) return 1 ;; esac
}

if [ -x "$BIN" ]; then
    echo "Como você quer deixar o sistema?"
    echo "  1) Desligar as funções do kit (cada uma volta ao valor de antes)  [padrão]"
    echo "  2) Voltar ao ponto salvo na instalação"
    echo "  3) Padrão de fábrica da distribuição"
    echo "  4) Deixar tudo como está agora"
    choice=1
    [ "$ASSUME_YES" = 1 ] || { read -r -p "Escolha [1-4]: " choice || choice=1; }
    case "${choice:-1}" in
        1) "$BIN" off-all || true ;;
        2) "$BIN" restore || true ;;
        3) "$BIN" factory-reset --yes || true ;;
        *) echo "Mantendo o visual atual." ;;
    esac
fi

rm -f "$BIN" "$DATA_HOME/applications/$APP_ID.desktop" \
      "$DATA_HOME/icons/hicolor/scalable/apps/$APP_ID.svg"
rm -rf "$APP_HOME/app" "$APP_HOME/uninstall.sh"
update-desktop-database -q "$DATA_HOME/applications" 2>/dev/null || true

if [ "$REMOVE_THEMES" = 1 ] && ask "Apagar os temas WhiteSur e o cursor McMojave da pasta pessoal?"; then
    rm -rf "$HOME"/.themes/WhiteSur-* "$DATA_HOME"/icons/WhiteSur* "$DATA_HOME"/icons/McMojave-cursors \
           "$HOME"/.icons/McMojave-cursors
fi

echo "✓ Gil Desk Kit removido."
[ -d "$APP_HOME/snapshots" ] && echo "  Seus pontos de restauração continuam em $APP_HOME/snapshots"
exit 0
