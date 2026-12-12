#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
runtime="${XDG_DATA_HOME:-$HOME/.local/share}/omarchy-toolbox"
session=()
if [[ -n ${WAYLAND_DISPLAY:-} && ${TOOLBOX_NO_SHELL:-0} != 1 ]] && command -v omarchy-shell >/dev/null && omarchy-shell shell ping >/dev/null 2>&1; then
  session=(--live)
fi
if [[ ${1:-} == --remove ]]; then
  "$runtime/.venv/bin/python" integrate.py "$runtime" --remove "${session[@]}"
  echo "Removed desktop and skill entries. The runtime remains in $runtime."
  exit
fi
if [[ -e "$runtime" && ! -f "$runtime/.toolbox" ]]; then
  echo "Refusing to replace $runtime" >&2
  exit 1
fi
cargo build --release --locked
mkdir -p "$runtime"
touch "$runtime/.toolbox"
cp pyproject.toml uv.lock catalog.json launch.py "$runtime"
mkdir -p "$runtime/kit"
cp kit/*.py "$runtime/kit/"
uv sync --project "$runtime" --frozen --python 3.13
install -m755 target/release/omarchy-toolbox "$runtime/omarchy-toolbox"
export TIKTOKEN_CACHE_DIR="${TIKTOKEN_CACHE_DIR:-$HOME/.cache/omarchy-toolbox/tokens}"
"$runtime/.venv/bin/python" -c 'import tiktoken; [tiktoken.get_encoding(n) for n in ("cl100k_base","o200k_base")]'
"$runtime/.venv/bin/python" integrate.py "$runtime" "$@" "${session[@]}"
# Only retire the unmodified window from the first release.
old="$runtime/kit/ui.py"
if [[ -f $old && ! -L $old && $(sha256sum < "$old") == b67cb31723f6cdbcafc3aa90a4ce51c618e49e710f9d764ab06f535ca5f55cbb* ]]; then
  rm "$old"
fi
if (( ! ${#session[@]} )); then
  echo "In Omarchy, run omarchy-shell shell rescanPlugins and omarchy plugin enable io.github.parkerrdev.toolbox."
fi
echo "Toolbox installed. Press Super+Space and search for a tool. In Files press F5."
