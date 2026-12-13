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

# Every step below stops at its first error, even where errexit is off (as
# inside `recover || ...`), so a failed undo keeps its record for the next run.
discard() {
  local gone
  gone=$(mktemp -u "$1.gone.XXXXXX") || return 1
  mv -T "$1" "$gone" || return 1
  rm -rf "$gone" || return 1
}

# Create the transaction whole: marked in a private directory, then renamed
# into place, so an interruption never leaves an unmarked one behind.
begin() {
  local new
  new=$(mktemp -d "$txn.new.XXXXXX") || return 1
  touch "$new/.toolbox" "${@/#/$new/}" || return 1
  mv -T "$new" "$txn" || return 1
}

# Undo a setup that did not commit, or clear up after one that did.
recover() {
  local leftover
  for leftover in "$runtime".new.* "$txn".new.* "$runtime".gone.* "$runtime".*.gone.*; do
    if [[ -e $leftover ]]; then
      rm -rf "$leftover" || return 1
    fi
  done
  # The fixed backup an earlier release of this installer used.
  if [[ -d $runtime.old && -f $runtime.old/.toolbox ]]; then
    if [[ -e $runtime ]]; then
      discard "$runtime.old" || return 1
    else
      mv -T "$runtime.old" "$runtime" || return 1
    fi
  fi
  [[ -d $txn ]] || return 0
  if [[ -f $txn/remove || ! -e $runtime || -e $runtime/.uncommitted ]]; then
    if [[ -f $txn/journal.json ]]; then
      python journal.py "$txn/journal.json" || return 1
    fi
    if [[ ! -f $txn/remove ]]; then
      if [[ -e $runtime ]]; then
        discard "$runtime" || return 1
      fi
      if [[ -d $txn/backup ]]; then
        mv -T "$txn/backup" "$runtime" || return 1
      fi
    fi
    if (( ${#session[@]} )); then
      omarchy-shell shell rescanPlugins >/dev/null 2>&1 || true
    fi
    echo "Undid an unfinished Toolbox setup." >&2
  fi
  discard "$txn" || return 1
}

finish() {
  local status=$?
  if [[ -n $stage && -e $stage ]]; then rm -rf "$stage"; fi
  if [[ -d $txn ]]; then
    status=1
    if recover; then
      echo "Setup failed. The previous Toolbox installation is unchanged." >&2
    else
      echo "Setup failed and could not be undone yet. Its record is kept in $txn; run ./install.sh again to finish undoing it." >&2
    fi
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
if ! recover; then
  echo "Could not undo an unfinished Toolbox setup. Its record is kept in $txn; fix the error above and run ./install.sh again." >&2
  exit 1
fi
trap finish EXIT

if [[ ${1:-} == --remove ]]; then
  begin remove
  "$runtime/.venv/bin/python" integrate.py "$runtime" --remove --journal "$txn/journal.json" "${session[@]}"
  # Commit.
  rm "$txn/remove"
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
begin
if [[ -e $runtime ]]; then
  mv -T "$runtime" "$txn/backup"
fi
mv -T "$stage" "$runtime"
stage=
"$runtime/.venv/bin/python" integrate.py "$runtime" --journal "$txn/journal.json" "$@" "${session[@]}"
# Commit.
rm "$runtime/.uncommitted"
discard "$txn"
if (( ! ${#session[@]} )); then
  echo "In Omarchy, run omarchy-shell shell rescanPlugins and omarchy plugin enable io.github.parkerrdev.toolbox."
fi
echo "Toolbox installed. Press Super+Space and search for a tool. In Files press F5."
