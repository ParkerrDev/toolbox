# Toolbox

Press **Super+Space**, type a tool name and press **Enter**. Toolbox keeps the input, choices and result in one Omarchy menu. It opens on demand and closes when you copy or save.

- **Format JSON**. Paste text, press Enter to see the result, then Enter again to copy.
- **Resize an image**. In Files, right-click a picture and choose **Image Tools → Resize**. Enter the width in pixels, check the preview and press Enter to save beside the original.
- **Convert images**. Select pictures in Files, choose **Image Tools → Convert**, then pick the new format. Toolbox adds a number if a filename already exists.

## Install on Omarchy

Install Rust with Cargo, uv, FFmpeg, file, fontconfig, librsvg, Tesseract with English data and GnuPG. Screen capture uses wf-recorder. The menu uses Omarchy's Quickshell, wl-clipboard and notify-send. The installer uses uv to resolve the locked Python 3.13 environment and downloads two tokenizer vocabularies.

```sh
git clone https://github.com/ParkerrDev/toolbox.git
cd toolbox
./install.sh
```

The installer adds searchable actions to Super+Space, enables the menu overlay and installs a Folio plugin. It links the launcher in `~/.local/bin`. Press **F5** in an existing Files window to refresh its actions. If installed outside a running Omarchy session, run `omarchy-shell shell rescanPlugins` and `omarchy plugin enable io.github.parkerrdev.toolbox` once in the session.

## In the menu

Type to filter, use **↑** and **↓** to choose, then press **Enter** or click a row. **Esc** clears the search, goes back one step or closes the menu. Click outside to dismiss it. Unsaved results last until the menu closes.

| Key | Action |
| --- | --- |
| Ctrl+K | Find another tool. Files stay selected. |
| Shift+Enter | Insert a line break in text. |
| Ctrl+O | Choose files from the input or settings menu. |
| Tab | Select several files in order, or reach the extra action below a text field. |
| Ctrl+Enter | Apply settings. |
| Ctrl+C | Copy a result. |
| Ctrl+S | Save a copy beside the source, or in Downloads when available. |

**Save to folder** lets you pick a destination. **Use in another tool** carries the result forward and **Undo last step** returns to the prior result. In **Photo Editor**, drag on the picture to crop. The first selected picture is the base and additional pictures are overlays. Browser tests and HTML playgrounds offer an explicit **Save and open in browser** action.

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

Run `./check.sh` with Rustfmt, Clippy and ShellCheck installed. It checks the Rust launcher, Python code, catalog, example executions, generated artifacts, protocol and reversible installation. On Omarchy it also checks the overlay manifest and menu models using Node. With agent-ws and jq installed, run [tests/overlay.sh](tests/overlay.sh) for a graphical test on a disposable desk. Add `--installed` to test the installed launcher and overlay.

[Coverage and limits](COVERAGE.md) explains what was compared, what was tested and which features are narrower than the reference sites.
