#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
runtime="${XDG_DATA_HOME:-$HOME/.local/share}/omarchy-toolbox"
if [[ ${1:-} == --remove ]]; then
  "$runtime/.venv/bin/python" integrate.py "$runtime" --remove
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
"$runtime/.venv/bin/python" integrate.py "$runtime" "$@"
echo "Toolbox installed. Press Super+Space and search for a tool. In Files press F5."
