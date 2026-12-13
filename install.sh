#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
runtime="${XDG_DATA_HOME:-$HOME/.local/share}/omarchy-toolbox"
# The transaction holds the previous runtime and a record of every desktop
# file as it was, until setup commits. A runtime holding .uncommitted has not.
txn="$runtime.txn"
stage=
session=()
if [[ -n ${WAYLAND_DISPLAY:-} && ${TOOLBOX_NO_SHELL:-0} != 1 ]] && command -v omarchy-shell >/dev/null && omarchy-shell shell ping >/dev/null 2>&1; then
  session=(--live)
fi

python() {
  local py
  for py in "$(command -v python3 || true)" "$txn/backup/.venv/bin/python" "$runtime/.venv/bin/python"; do
    if [[ -n $py && -x $py ]]; then
      "$py" -I "$@"
      return
    fi
  done
  echo "No Python found to undo the interrupted Toolbox setup" >&2
  return 1
}

discard() {
  local gone
  gone=$(mktemp -u "$1.gone.XXXXXX")
  mv "$1" "$gone"
  rm -rf "$gone"
}

# Undo a setup that did not commit, or clear up after one that did.
recover() {
  local leftover
  for leftover in "$runtime".new.* "$runtime".gone.* "$runtime".*.gone.*; do
    if [[ -e $leftover ]]; then
      rm -rf "$leftover"
    fi
  done
  # The fixed backup an earlier release of this installer used.
  if [[ -d $runtime.old && -f $runtime.old/.toolbox ]]; then
    if [[ -e $runtime ]]; then discard "$runtime.old"; else mv "$runtime.old" "$runtime"; fi
  fi
  [[ -d $txn ]] || return 0
  if [[ -f $txn/remove || ! -e $runtime || -e $runtime/.uncommitted ]]; then
    if [[ -f $txn/journal.json ]]; then
      python journal.py "$txn/journal.json"
    fi
    if [[ ! -f $txn/remove ]]; then
      if [[ -e $runtime ]]; then discard "$runtime"; fi
      if [[ -d $txn/backup ]]; then mv "$txn/backup" "$runtime"; fi
    fi
    if (( ${#session[@]} )); then
      omarchy-shell shell rescanPlugins >/dev/null 2>&1 || true
    fi
    echo "Undid an unfinished Toolbox setup." >&2
  fi
  discard "$txn"
}

finish() {
  local status=$?
  if [[ -n $stage && -e $stage ]]; then rm -rf "$stage"; fi
  if [[ -d $txn ]]; then
    recover || status=1
    echo "Setup failed. The previous Toolbox installation is unchanged." >&2
  fi
  exit "$status"
}

for dir in "$runtime" "$txn"; do
  if [[ -e $dir && ! -f $dir/.toolbox ]]; then
    echo "Refusing to replace $dir" >&2
    exit 1
  fi
done
mkdir -p "$(dirname "$runtime")"
# One setup or removal at a time.
exec 9>>"$runtime.lock"
if ! flock -n 9; then
  echo "Waiting for another Toolbox setup to finish…" >&2
  flock 9
fi
recover
trap finish EXIT

if [[ ${1:-} == --remove ]]; then
  mkdir "$txn"
  touch "$txn/.toolbox" "$txn/remove"
  "$runtime/.venv/bin/python" integrate.py "$runtime" --remove --journal "$txn/journal.json" "${session[@]}"
  discard "$txn"
  echo "Removed desktop and skill entries. The runtime remains in $runtime."
  exit
fi

cargo build --release --locked

# Build and check the new runtime beside the running one. Nothing the
# desktop uses changes until every step here has passed.
stage=$(mktemp -d "$runtime.new.XXXXXX")
mkdir "$stage/kit"
touch "$stage/.toolbox" "$stage/.uncommitted"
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

# Swap in the checked runtime. Until the commit below, an interruption at any
# point is undone by the next run, and a failure here is undone on exit.
mkdir "$txn"
touch "$txn/.toolbox"
if [[ -e $runtime ]]; then
  mv "$runtime" "$txn/backup"
fi
mv "$stage" "$runtime"
stage=
"$runtime/.venv/bin/python" integrate.py "$runtime" --journal "$txn/journal.json" "$@" "${session[@]}"
# Commit.
rm "$runtime/.uncommitted"
discard "$txn"
if (( ! ${#session[@]} )); then
  echo "In Omarchy, run omarchy-shell shell rescanPlugins and omarchy plugin enable io.github.parkerrdev.toolbox."
fi
echo "Toolbox installed. Press Super+Space and search for a tool. In Files press F5."
