# Coverage and limits

The 2026-12-11 snapshot uses the [All The Damn Tools catalog](https://allthedamn.tools/), [JellyKit tools](https://jellykit.site/tools/) and [Photo Editor](https://jellykit.site/tools/photo-editor/). [catalog.json](catalog.json) maps each command to its source pages.

## Scope

The inventory includes 551 English JellyKit tool routes and 213 All The Damn Tools routes, including conversion presets. It excludes translated copies, category pages, marketing and policy pages. Combining shared slugs leaves 695 command IDs. Twelve more IDs share a display name with another command. They remain searchable, with one row per name plus the picker.

Static analysis of the public JavaScript and the two sitemaps established the names, accepted input families, related presets and grouping. No site bundle runs in Toolbox. The analysis did not exercise every source-site control, verify every edge case or establish exact feature parity. The project implements the operations independently.

| Evidence | Boundary |
| --- | --- |
| All The Damn Tools, static graph ev_9040044f96ad3047948ea5120fba2cc8a809654fc3bd8da569d9d80ca89c9ad6 | Home page chunks and embedded catalog |
| JellyKit, static graph ev_ba6639c631e48335bf83353d3cdf8d6f667ed54c2de69ea618fa01f8daeb4f3d | Home page and Photo Editor chunks, tool registry and loader |

## Verification

- Each of 658 noninteractive IDs runs on an example. Generated images, PDFs and audio/video files are reopened. Separate assertions cover selected dimensions, text, crypto round trips, page order, redaction, media duration, filenames and overwrite handling.
- The other 37 IDs use local test data and generated keys where possible. Four external request handlers and four capture actions use mocks. Countdown tests check initialization. Browser checks generate local pages. Those checks do not establish real device behavior, timing accuracy, online service availability or browser rendering.
- An MCP client starts a server, inspects discovery, runs text and image actions, checks truncation and verifies rejection of a capture request.
- Menu tests route every ID, exercise drafts, previews, masking, error recovery and undo, and check safe saving. The separate graphical check runs keyboard search, JSON formatting, clipboard copy and image resizing through a disposable IPC host. Stock Omarchy and Vetro use the same menu extension. Folio passes its selection as arguments, with the chosen action in FOLIO_TARGET.

## Differences to keep in mind

- The editors use a common preview and export workflow. Photo layers share a position and opacity. Background removal is color-based, watermark cleanup blurs a rectangle, tier lists use entered ranks and the filters are approximations. Device frames are simple compositions.
- PDF signatures are typed marks. Text removal and comparison operate on selectable text. Scans, hidden content and unusual layouts need a separate review. Office conversion extracts text and cells, and Markdown export uses a structural conversion. PDF permissions are viewer-enforced. ZIP extraction flattens folders, rejects links and refuses name collisions.
- Studios expose common operations through selectors. Charts use the first two columns. Reference tables, generators, typography, social templates and business documents use smaller presets. The OAuth token action produces a random string and does not contact an authorization server. The test card action returns a sandbox example. Calculators use the displayed inputs, simple assumptions and approximate formulas.
- Browser previews, checks and explicit requests are user initiated. The HTTP client is GET-only. IP lookup uses ipinfo.io, and the public IP action uses ipify. Metadata tools accept pasted markup. Browser pages are local. The server does not launch those pages.
- The limits include 128 inputs, 1 MiB of text, 40 megapixels for a source image, 128 rendered PDF pages per request and 60 seconds per capture. Heavy operations can hit the worker timeout or memory limit. Restore originals from your own backups when editing valuable files.
