# Toolbox

Resize photos, format JSON and run other small tools from the Omarchy menu.

[Watch the 26-second demo](https://raw.githubusercontent.com/ParkerrDev/toolbox/master/assets/toolbox.mp4) · [Use with agents](#agents) · [Browse the catalog](catalog.json)

[![Toolbox for Omarchy. Resize a sunset image directly in the menu.](preview.webp)](https://raw.githubusercontent.com/ParkerrDev/toolbox/master/assets/toolbox.mp4)

<details>
<summary><b>Try a tool</b></summary>

Click the toolbox in your bar, type a tool name and press **Enter**. The optional desktop integration also adds Super+Space and Files actions.

- **Format JSON**. Paste text, press Enter to see the result, then Enter again to copy.
- **Resize an image**. In Files, right-click a picture and choose **Image Tools → Resize**. Enter the width in pixels, check the preview and press Enter to save beside the original.
- **Convert images**. Select pictures in Files, choose **Image Tools → Convert**, then pick the new format. Toolbox adds a number if a filename already exists.

</details>

<details>
<summary><a name="install-on-omarchy"></a><b>Install on Omarchy</b></summary>

Install from the marketplace or run

```sh
omarchy plugin add https://github.com/ParkerrDev/toolbox.git --enable
```

Click the toolbox in the bar. You can also open it with `omarchy-shell shell summon io.github.parkerrdev.toolbox '{}'`. The bundled text, JSON, CSV and calculator tools work offline using system Python. The plugin leaves your menu and Files configuration alone.

For tools such as image resizing and PDF merging, choose **Download and continue** in the panel. This uses uv to cache the locked Python wheels from PyPI for your system Python. It requires no compiler, service or system package changes. Remove the cache under `~/.cache/omarchy-toolbox` to clear these downloads. Use Python 3.12 to 3.14. The plugin runs system Python in isolated mode and loads optional packages only from a private cache. Linked paths, shared writable directories or folders controlled by another account leave the offline tools available.

### Optional desktop integration

For Super+Space, Files, the CLI, agent support, CSS minification and SVG optimization, use the full installer from the existing checkout. It needs Git, Rust with Cargo, a C toolchain and uv. It prepares Python 3.13 and two tokenizer vocabularies. Individual tools use wl-clipboard, notify-send, FFmpeg, file, fontconfig, librsvg, Tesseract with English data, GnuPG or wf-recorder.

```sh
cd ~/.config/omarchy/plugins/io.github.parkerrdev.toolbox
./install.sh
```

If you already manage a separate checkout, run the script there instead. The installer adds searchable actions to Super+Space, enables the menu overlay and installs a Folio plugin. It links the launcher in `~/.local/bin`. Press **F5** in an existing Files window to refresh its actions. If installed outside a running Omarchy session, run `omarchy-shell shell rescanPlugins` and `omarchy plugin enable io.github.parkerrdev.toolbox` once in the session.

</details>

<details>
<summary><a name="in-the-menu"></a><b>In the menu</b></summary>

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

</details>

<details>
<summary><a name="update-or-remove"></a><b>Update or remove</b></summary>

For a standard installation use `omarchy plugin update io.github.parkerrdev.toolbox` or `omarchy plugin remove io.github.parkerrdev.toolbox`.

If you added desktop integration, rerun `./install.sh` after updates to refresh that runtime. The installer leaves edited integration files and menu entries alone. It builds and checks the new runtime beside the running one, swaps it in only after that passes, and keeps the previous runtime and a record of every desktop file it changes until setup finishes. If setup fails or is interrupted, that run or the next one puts everything back. Only one setup or removal runs at a time.

Only if you added desktop integration, run `./install.sh --remove` **before** removing the plugin. This disables the overlay and removes Toolbox's managed menu, Files actions, launcher link and installed skill. The runtime in `~/.local/share/omarchy-toolbox` (or `$XDG_DATA_HOME/omarchy-toolbox`) and package caches remain. A marketplace checkout belongs to Omarchy. Remove it last with `omarchy plugin remove io.github.parkerrdev.toolbox`. Remove a manually registered server with `codex mcp remove omarchy-toolbox`.

</details>

<details>
<summary><a name="data-and-permissions"></a><b>Data and permissions</b></summary>

Local conversions run in a worker process. Copy and paste use the Wayland clipboard. Save creates files in the selected directory. Temporary results are cleared when the menu closes. An explicit browser preview saves local HTML and opens it in the default browser. Only run scripts you trust.

IP and HTTP tools ask before making requests. Public IP lookup uses ipify and address lookup uses ipinfo.io. Camera, microphone and screen capture start only when you choose the capture action. See [limits and supported operations](COVERAGE.md).

</details>

<details>
<summary><a name="agents"></a><b>Agents</b></summary>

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

</details>

<details>
<summary><a name="checks"></a><b>Checks</b></summary>

Run `./check.sh` with Rustfmt, Clippy and ShellCheck installed. It checks the Rust launcher, Python code, catalog, example executions, generated artifacts, protocol and reversible installation. On Omarchy it also checks the overlay manifest and menu models using Node. With agent-ws and jq installed, run [tests/overlay.sh](tests/overlay.sh) for a graphical test on a disposable desk. Add `--installed` to test the installed launcher and overlay.

[Coverage and limits](COVERAGE.md) explains what was compared, what was tested and which features are narrower than the reference sites.

</details>

<details>
<summary><a name="license-and-artwork"></a><b>License and artwork</b></summary>

[MIT](LICENSE) · [Vector mark](plugin/toolbox.svg) · [PNG mark](assets/toolbox.png) · [Marketplace preview](preview.webp)

The demo uses a temporary Omarchy theme, sample files, original artwork and music. The recordings are cropped and edited for timing. Toolbox follows your desktop theme.

</details>
