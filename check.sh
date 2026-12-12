#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
cargo fmt --all -- --check
cargo clippy --locked --all-targets --all-features -- -D warnings
cargo test --locked --all-features
cargo build --release --locked
shellcheck check.sh install.sh tests/overlay.sh
uv sync --locked --python 3.13
.venv/bin/ruff check .
.venv/bin/ruff format --check .
.venv/bin/python -m unittest discover -s tests -v
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cp -R manifest.json plugin "$tmp/"
if command -v omarchy >/dev/null; then
  omarchy plugin validate "$tmp"
  .venv/bin/python -c 'import integrate;print(integrate.updated("{}"))' > "$tmp/menu.jsonc"
  node tests/menu.cjs "$tmp/menu.jsonc"
fi
cp target/release/omarchy-toolbox catalog.json launch.py "$tmp/"
ln -s "$PWD/kit" "$PWD/.venv" "$tmp/"
"$tmp/omarchy-toolbox" search image resize | grep -Fx image-resize
printf '%s\n' '{"key":"uppercase","text":"hello"}' | "$tmp/omarchy-toolbox" run | grep HELLO
