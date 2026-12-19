<div align="center">

# 🎮 SwitchShelf

**A beautiful HTML5 catalog for your Nintendo Switch backups. Know at a glance what you have: Base, Update, DLC.**

[![Version](https://img.shields.io/github/v/release/nikkpap/SwitchShelf?label=version&color=e60012)](../../releases/latest)
![Platform](https://img.shields.io/badge/platform-Windows-00c3e3)
![Python](https://img.shields.io/badge/python-3.10%2B-3776ab)
![Languages](https://img.shields.io/badge/UI-English%20%7C%20Ελληνικά-9b7bff)

**English** · [Ελληνικά](README.el.md)

<img src="docs/screenshots/catalog-dark.png" alt="SwitchShelf catalog, dark theme" width="100%">

</div>

> All titles, publishers and cover art in these screenshots are **fictional demo data** made for this README.

---

## ✨ Features

| | |
|---|---|
| 🔍 **Accurate detection** | Reads the Title ID, type (Base / Update / DLC) and exact version **from inside every NSP/NSZ** (`cnmt.xml` / ticket). File names don't matter. XCI files without an ID are matched by name. |
| ⬆️ **Updates** | Shows which update you have on disk (#number + date) and flags it ⚠️ when a newer one exists. A dedicated **Updates** tab lists everything that is behind; the update list is refreshed daily. |
| 🧩 **DLC** | How many you have out of how many exist (`DLC 3/5`), with a ✓ / ○ list. |
| ⚠️ **Problems** | Files in the wrong folder, duplicates, redundant old updates, Update/DLC without Base, unrecognised files. |
| 👁 **Auto-watch** | Drop a new game into the folder and the catalog updates itself once the copy finishes, with a tray notification. |
| 🌗 **Themes** | Auto / Light / Dark, remembered per browser. |
| 🌍 **Languages** | English and Ελληνικά, in both the app and the site. |
| 📄 **PDF export** | The whole catalog, or only the filtered view, with DLC lists and a problems page. |
| 📱 **Responsive** | Desktop, tablet and phone. Serve it from your NAS and browse from the couch. |
| 🚀 **Zero setup** | Installs its own dependencies on first run; can start with Windows and live in the tray. |

Title data comes from the free, community-maintained [titledb](https://github.com/blawar/titledb) and refreshes automatically every 7 days.

## 📸 Screenshots

<table>
<tr>
<td width="50%"><img src="docs/screenshots/catalog-light.png" alt="Light theme"><br><sub>Light theme</sub></td>
<td width="50%"><img src="docs/screenshots/game-dark.png" alt="Game details"><br><sub>Game details: Base / Update / DLC status, files, history</sub></td>
</tr>
<tr>
<td><img src="docs/screenshots/problems-dark.png" alt="Problems"><br><sub>Problems: wrong folder, duplicates, old updates…</sub></td>
<td><img src="docs/screenshots/updates-en.png" alt="Updates tab"><br><sub>Updates tab: what is behind and by how much</sub></td>
</tr>
<tr>
<td><img src="docs/screenshots/pdf-menu.png" alt="PDF menu"><br><sub>One-click PDF export</sub></td>
<td><img src="docs/screenshots/pdf-page.png" alt="PDF page" width="70%"><br><sub>Printable A4 catalog (<a href="docs/sample-catalog.pdf">sample PDF</a>)</sub></td>
</tr>
<tr>
<td><img src="docs/screenshots/app-en.png" alt="Desktop app"><br><sub>The desktop app: scan, auto-watch, tray</sub></td>
<td><img src="docs/screenshots/game-el.png" alt="Greek UI"><br><sub>Greek interface</sub></td>
</tr>
</table>

<p align="center">
<img src="docs/screenshots/mobile-grid.png" width="24%" alt="Mobile grid">
<img src="docs/screenshots/mobile-game.png" width="24%" alt="Mobile game">
<img src="docs/screenshots/mobile-light-el.png" width="24%" alt="Mobile light Greek">
</p>

## 🚀 Getting started

1. Install **Python 3.10+** for Windows from [python.org](https://www.python.org/downloads/) and tick **“Add Python to PATH”**.
2. Download `SwitchShelf_vX.Y.Z.pyw` from [**Releases**](../../releases/latest).
3. Double-click it. On first run it installs what it needs (PyQt6) **by itself**.
4. Choose your games folder (e.g. `Z:\`), press **🔄 Scan now**, then **🌐 Open catalog**.

> The first scan downloads the title database (~180 MB) and the covers, so it takes a few minutes. Later scans take seconds.

The catalog is written to `<games folder>\_SwitchShelf\` (`index.html`, `romslab.html`, `data.js`, `romslab-data.js`, `img\`). Open it in any browser, or serve that folder from your NAS (e.g. Synology Web Station).

### 🌐 Live catalog (GitHub Pages)

**Live:** https://nikkpap.github.io/SwitchShelf/ · RomSlab page: https://nikkpap.github.io/SwitchShelf/romslab.html

The local app and local server (`out_dir`, bridge on `127.0.0.1`) stay unchanged. If `sync_dir` points to the `site/` folder of a clone of this repo and `sync_key` is set in `%LOCALAPPDATA%\SwitchShelf\settings.json`, each scan writes `site/library.enc.json` (encrypted with your sync key) plus the public pages and commits/pushes to GitHub. On GitHub Pages the plain `data.js` is only a stub, so the pages fetch and decrypt `library.enc.json` in the browser (WebCrypto). The sync key never goes into the repository.

## 📁 Folder layout (recommended, not required)

```
Z:\
├── 1.BASE\
├── 2.UPDATE\
└── 3.DLC\<game name>\
```

If folder names contain `BASE` / `UPDATE` / `DLC`, SwitchShelf tells you when a file sits in the wrong one. Folders starting with `_` or `.` are ignored.

## ⌨️ Command line

```bat
python  SwitchShelf_v1.3.9.pyw --scan Z:\                 :: headless scan (e.g. Task Scheduler)
python  SwitchShelf_v1.3.9.pyw --scan Z:\ --out D:\site   :: custom output folder
python  SwitchShelf_v1.3.9.pyw --scan Z:\ --lang en       :: force language (el / en)
python  SwitchShelf_v1.3.9.pyw --scan Z:\ --sync-dir DIR --sync-key KEY   :: scan + sync to GitHub
python  SwitchShelf_v1.3.9.pyw --sync-only               :: re-sync the existing catalog without scanning
pythonw SwitchShelf_v1.3.9.pyw --tray                     :: start hidden in the tray
```

## 🛠 Development

- `src/app.py`: scanner, title database and PyQt6 app
- `src/template.html`: the local catalog site
- `src/romslab_template.html`: the RomSlab catalog site
- `.github/workflows/pages.yml` + `site/`: GitHub Pages deployment
- `python build.py`: builds `SwitchShelf_v<version>.pyw` (the version comes from `APP_VERSION`)

## 📝 Changelog

- **1.3.9**: Separate **RomSlab** catalog page (sync, platform filters NSP/XCI/NSZ/Switch 2/PS5/PC/Xbox, wishlist ⭐, universal search), encrypted GitHub Pages sync (`library.enc.json`, PBKDF2-SHA256 + AES-256-GCM, in-browser unlock), local bridge CORS for `https://*.github.io`.
- **1.2.0**: New ⬆️ **Updates** tab listing every game with a newer update, no update or missing DLC; update list refreshed **daily**.
- **1.1.0**: English / Greek in the app and the site; fully responsive game page (no more cut-off content); mobile header.
- **1.0.2**: Auto / Light / Dark theme, new colour palette, Inter + JetBrains Mono fonts.
- **1.0.1**: 📄 PDF export (all or filtered, with DLC and problems).
- **1.0.0**: First release.

## ⚖️ Disclaimer

SwitchShelf **does not contain, download or share any games**. It only lists files you already have on your own storage. Nintendo Switch is a trademark of Nintendo; this project is not affiliated with or endorsed by Nintendo. Cover art and descriptions shown in the catalog are fetched from public metadata at runtime and are not distributed with this project.

---

<div align="center">

Made by **Nikolaos K. Paridis (aka nikkpap)** · ALU DEV TEAM

</div>
