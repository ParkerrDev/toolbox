#!/usr/bin/env bash
# Run on a disposable nested Hyprland desk. Never send keys to the current display.
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d)
desk=$(agent-ws new "tools-$$")
cleanup() {
  agent-ws close "$desk" >/dev/null
  rm -rf "$tmp"
}
trap cleanup EXIT
mkdir "$tmp"/{shell,bin,runtime}
for item in /usr/share/omarchy/shell/*; do
  if [[ $(basename "$item") != shell.qml ]]; then ln -s "$item" "$tmp/shell/"; fi
done
cp tests/overlay.qml "$tmp/shell/shell.qml"
ln -s /usr/bin/true "$tmp/bin/notify-send"
runtime="$tmp/runtime"
qml="$PWD/plugin/Toolbox.qml"
if [[ ${1:-} == --installed ]]; then
  runtime="${XDG_DATA_HOME:-$HOME/.local/share}/omarchy-toolbox"
  qml="$HOME/.config/omarchy/plugins/io.github.parkerrdev.toolbox/plugin/Toolbox.qml"
else
  touch "$runtime/.toolbox"
  cp target/release/omarchy-toolbox "$runtime"
  ln -s "$PWD"/{.venv,launch.py,kit,catalog.json} "$runtime/"
fi
.venv/bin/python -c 'from PIL import Image; import sys; Image.new("RGB",(480,320),"#185883").save(sys.argv[1])' "$tmp/desk sample.png"

on_desk() {
  agent-ws run --desk "$desk" env "PATH=$tmp/bin:$PATH" OMARCHY_PATH="$tmp" \
    TOOLBOX_RUNTIME="$runtime" TOOLBOX_QML="file://$qml" "$@"
}
# Redirection runs inside the desk, after agent-ws has set its display.
cat > "$tmp/client" <<'CLIENT'
set -eu
case "$1" in
  host) exec qs -p "$OMARCHY_PATH/shell" --no-color > "$OMARCHY_PATH/log" 2>&1 ;;
  step) qs ipc -n -p "$OMARCHY_PATH/shell" call -- shell step > "$OMARCHY_PATH/step" 2>/dev/null ;;
  paste) wl-paste -n > "$OMARCHY_PATH/paste" ;;
esac
CLIENT
on_desk bash "$tmp/client" host
wait_for() {
  local target=$1
  for _ in {1..24}; do
    on_desk bash "$tmp/client" step
    sleep 0.13
    if grep -qF -- "$target" "$tmp/step" 2>/dev/null; then return; fi
  done
  agent-ws shot "$desk" "$tmp/error.png" >/dev/null
  tesseract "$tmp/error.png" stdout --psm 11 2>/dev/null || true
  echo "Expected $target" >&2
  cat "$tmp/step" "$tmp/log" >&2
  exit 1
}
wait_for closed
on_desk env FOLIO_TARGET=image-resize "$runtime/omarchy-toolbox" folio "$tmp/desk sample.png"
wait_for 'Width in pixels|edit|480 × 320'
agent-ws type "$desk" 240
agent-ws key "$desk" Return
wait_for '240 × 160|Save a copy'
agent-ws key "$desk" Return
wait_for closed
.venv/bin/python -c 'from PIL import Image; import sys; assert Image.open(sys.argv[1]).size==(240,160)' "$tmp/desk sample-1.png"
on_desk "$runtime/omarchy-toolbox" choose
wait_for 'Toolbox|'
agent-ws type "$desk" 'resize image'
wait_for '|Image Resizer|'
agent-ws key "$desk" Escape
agent-ws type "$desk" 'json formatter'
wait_for '|JSON Formatter|'
agent-ws key "$desk" Return
wait_for 'JSON Formatter|text'
agent-ws type "$desk" '{"example":"<b>plain</b>"}'
agent-ws key "$desk" Return
wait_for 'JSON Formatter|||Copy result'
agent-ws key "$desk" Return
wait_for closed
on_desk bash "$tmp/client" paste
for _ in {1..20}; do
  if [[ -s $tmp/paste ]]; then break; fi
  sleep 0.1
done
jq -e '.example == "<b>plain</b>"' "$tmp/paste" >/dev/null
if grep -E 'ReferenceError|TypeError|Binding loop|Unable to assign' "$tmp/log"; then exit 1; fi
echo "Menu search, text copy, Folio target and save passed on a disposable desk."
