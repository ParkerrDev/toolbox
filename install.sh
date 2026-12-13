#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
runtime="${XDG_DATA_HOME:-$HOME/.local/share}/omarchy-toolbox"
stage="$runtime.new"
old="$runtime.old"
session=()
if [[ -n ${WAYLAND_DISPLAY:-} && ${TOOLBOX_NO_SHELL:-0} != 1 ]] && command -v omarchy-shell >/dev/null && omarchy-shell shell ping >/dev/null 2>&1; then
  session=(--live)
fi
if [[ ${1:-} == --remove ]]; then
  "$runtime/.venv/bin/python" integrate.py "$runtime" --remove "${session[@]}"
  echo "Removed desktop and skill entries. The runtime remains in $runtime."
  exit
fi
for dir in "$runtime" "$stage" "$old"; do
  if [[ -e $dir && ! -f $dir/.toolbox ]]; then
    echo "Refusing to replace $dir" >&2
    exit 1
  fi
done
# An interrupted earlier upgrade left the previous runtime aside. Put it back.
if [[ -d $old && ! -e $runtime ]]; then
  mv "$old" "$runtime"
fi
rm -rf "$stage" "$old"
trap 'rm -rf "$stage"' EXIT
cargo build --release --locked

# Build and check the new runtime beside the running one. Nothing the
# desktop uses changes until every step here has passed.
mkdir -p "$stage/kit"
touch "$stage/.toolbox"
cp pyproject.toml uv.lock catalog.json launch.py "$stage"
cp kit/*.py "$stage/kit/"
# Keep a first-release window the user edited. An unmodified one is retired.
legacy="$runtime/kit/ui.py"
if [[ -f $legacy && ! -L $legacy && $(sha256sum < "$legacy") != b67cb31723f6cdbcafc3aa90a4ce51c618e49e710f9d764ab06f535ca5f55cbb* ]]; then
  cp -p "$legacy" "$stage/kit/ui.py"
fi
if [[ -f $runtime/integration.json ]]; then
  cp -p "$runtime/integration.json" "$stage/"
fi
if [[ -d $runtime/.venv ]]; then
  cp -a "$runtime/.venv" "$stage/.venv"
fi
uv sync --project "$stage" --frozen --python 3.13
install -m755 target/release/omarchy-toolbox "$stage/omarchy-toolbox"
export TIKTOKEN_CACHE_DIR="${TIKTOKEN_CACHE_DIR:-$HOME/.cache/omarchy-toolbox/tokens}"
"$stage/.venv/bin/python" -I -c 'import tiktoken; [tiktoken.get_encoding(n) for n in ("cl100k_base","o200k_base")]'
grep -Fxq image-resize <<<"$("$stage/omarchy-toolbox" search image resize)"
grep -q OK <<<"$(printf '%s\n' '{"key":"uppercase","text":"ok"}' | "$stage/omarchy-toolbox" run)"

# Swap in the checked runtime. If the desktop integration fails, it restores
# its own files and the previous runtime comes back.
if [[ -e $runtime ]]; then
  mv "$runtime" "$old"
fi
mv "$stage" "$runtime"
if ! "$runtime/.venv/bin/python" integrate.py "$runtime" "$@" "${session[@]}"; then
  rm -rf "$runtime"
  if [[ -e $old ]]; then
    mv "$old" "$runtime"
  fi
  echo "Setup failed. The previous Toolbox installation is unchanged." >&2
  exit 1
fi
rm -rf "$old"
if (( ! ${#session[@]} )); then
  echo "In Omarchy, run omarchy-shell shell rescanPlugins and omarchy plugin enable io.github.parkerrdev.toolbox."
fi
echo "Toolbox installed. Press Super+Space and search for a tool. In Files press F5."
