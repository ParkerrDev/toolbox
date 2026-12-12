# Toolbox

Search for an action with **Super+Space**, or right-click a selection in **Files**. Convert a batch of pictures, reorder a PDF, extract a clip, or clean up text. Toolbox starts on demand. It saves new files and leaves the sources alone.

## Install on Omarchy

Install Rust with Cargo, uv, FFmpeg, file, fontconfig, librsvg, Tesseract with English data and GnuPG. Screen capture uses wf-recorder. The desktop needs a working Wayland Qt setup. The installer uses uv to resolve the locked Python 3.13 environment and downloads two tokenizer vocabularies.

```sh
git clone https://github.com/ParkerrDev/toolbox.git
cd toolbox
./install.sh
```

The installer adds one Toolbox section to the existing menu, installs a Folio plugin, copies the runtime to the user data directory and links the launcher in `~/.local/bin`. F5 reloads plugins in an existing Files window. An optional bar button is available in the Omarchy widget chooser. Installing only the widget does not install the engine.

- **Super+Space** searches the whole menu. Try `resize image`, `merge pdf`, `qr code` or `format json`.
- **Files** offers shortcuts for images, PDFs, text, audio and video. **Open in Toolbox** keeps the selection available for other actions.
- **Ctrl+K** searches within the window. Use the arrow keys and Enter to select a tool. **Ctrl+O** opens files and **Ctrl+Enter** runs the current operation.
- **Photo Editor** treats the first picture as a base and any additional pictures as overlays. Drag on the image for a crop. Preview, then use the result as the next input or undo a step. **Ctrl+S** chooses a folder for a copy. Repeated filenames get a numbered suffix.
- **Ctrl+Shift+C** copies the result. Closing the window clears its temporary files. Save the results you want to keep.

Rerun the installer to update. It refuses to replace edited integration files or a modified managed menu section. `./install.sh --remove` removes its desktop entries, launcher and installed skill, retaining the runtime and package caches. Remove a manually registered server with `codex mcp remove omarchy-toolbox`.

## Agents

```sh
./install.sh --agents
codex mcp add omarchy-toolbox -- "$HOME/.local/bin/omarchy-toolbox" mcp
```

Other MCP clients can use the same executable with the single argument `mcp` over stdio. The [skill](skills/omarchy-toolbox/SKILL.md) is also usable with the CLI.

| MCP tool | Purpose |
| --- | --- |
| `find` | Return up to eight IDs and input kinds. |
| `describe` | Read options, defaults and a sample for one ID. |
| `apply` | Run a local action. Return a short preview and up to six paths. |

```sh
omarchy-toolbox search resize
printf '%s\n' '{"key":"json-formatter","text":"{\"a\":1}"}' | omarchy-toolbox run
printf '%s\n' '{"key":"image-resize","files":["/tmp/input.png"],"options":{"width":"800"},"output":"/tmp"}' | omarchy-toolbox run
```

Give file inputs as absolute paths. Set `output` to an existing absolute directory to keep artifacts and full text. MCP previews default to 600 characters. Explicit network requests, device use, timers, browser tests, private keys and operations requiring passwords stay in the desktop interface. No HTTP listener is started. Clients can read local files with your account's permissions. Connect only trusted clients.

## Checks

Run `./check.sh` with Rustfmt, Clippy and ShellCheck installed. It checks the Rust launcher, Python code, catalog, example executions, generated artifacts, protocol and reversible installation. On Omarchy it also checks the widget manifest and installed menu models using Node. The graphical regression test in [tests/desktop.py](tests/desktop.py) is for a separate test desktop.

[Coverage and limits](COVERAGE.md) explains what was compared, what was tested and which features are narrower than the reference sites.
