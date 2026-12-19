# -*- coding: utf-8 -*-
"""
SwitchShelf - Κατάλογος παιχνιδιών Nintendo Switch (backups) σε HTML5
Σαρώνει έναν φάκελο (π.χ. Z:\\ του NAS) για .nsp/.nsz/.xci/.xcz, βρίσκει Base / Update / DLC,
κατεβάζει στοιχεία από το δωρεάν titledb (github.com/blawar/titledb) και φτιάχνει site καταλόγου.
Βρίσκει κάθε παιχνίδι και στη RomSlab (romslab.com) και από τον κατάλογο HTML μπορείς με ένα κλικ
να δεις τους συνδέσμους λήψης (Base / Update / DLC / Mirror) και να ξεκινήσεις αυτόματη λήψη.

Developer : Nikolaos K. Paridis (aka nikkpap)
Team      : ALU DEV TEAM
"""
APP_NAME = "SwitchShelf"
APP_VERSION = "1.3.9"
APP_CREDIT = "Nikolaos K. Paridis (aka nikkpap)"
APP_TEAM = "ALU DEV TEAM"

import os, sys, re, json, time, gzip, struct, threading, unicodedata, difflib, urllib.request, urllib.parse, shutil
import subprocess, socket, webbrowser, html as _html, importlib, site, base64, hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

# --------------------------------------------------------------------------------------
# 0. Αυτόματη εγκατάσταση εξαρτήσεων (μόνο για το γραφικό περιβάλλον)
# --------------------------------------------------------------------------------------
def ensure_dependencies():
    try:
        import PyQt6  # noqa
        return
    except ImportError:
        pass
    import subprocess
    py = sys.executable
    if py.lower().endswith("pythonw.exe"):
        py = py[:-len("pythonw.exe")] + "python.exe"
    flags = 0x08000000 if os.name == "nt" else 0  # CREATE_NO_WINDOW
    result = {"rc": None}

    def run():
        try:
            result["rc"] = subprocess.call([py, "-m", "pip", "install", "--upgrade", "--user", "PyQt6"],
                                           creationflags=flags)
        except Exception:
            result["rc"] = -1
    t = threading.Thread(target=run, daemon=True)
    t.start()
    try:
        import tkinter as tk
        root = tk.Tk()
        root.title(f"{APP_NAME} - Πρώτη εκκίνηση / First run")
        root.geometry("470x130")
        root.configure(bg="#14171f")
        tk.Label(root, text="Εγκατάσταση PyQt6… / Installing PyQt6…\nΠερίμενε λίγο – Please wait (only the first time)",
                 fg="white", bg="#14171f", font=("Segoe UI", 11)).pack(expand=True)

        def poll():
            if t.is_alive():
                root.after(300, poll)
            else:
                root.destroy()
        poll()
        root.mainloop()
    except Exception:
        t.join()
    t.join()
    try:
        import importlib, site
        importlib.invalidate_caches()
        try:
            sys.path.append(site.getusersitepackages())
        except Exception:
            pass
        import PyQt6  # noqa
    except ImportError:
        os.execv(sys.executable, [sys.executable] + sys.argv)


# --------------------------------------------------------------------------------------
# 1. Ρυθμίσεις / φάκελοι
# --------------------------------------------------------------------------------------
def data_dir():
    base = os.environ.get("LOCALAPPDATA") if os.name == "nt" else None
    d = os.path.join(base, APP_NAME) if base else os.path.join(os.path.expanduser("~"), ".switchshelf")
    os.makedirs(d, exist_ok=True)
    return d


DEFAULT_SETTINGS = {
    "root": "Z:\\" if os.name == "nt" else "",
    "out_dir": "",                # κενό = <root>\_SwitchShelf
    "auto_watch": True,
    "interval": 60,               # δευτερόλεπτα
    "start_with_windows": False,
    "minimize_to_tray": True,
    "db_max_age_days": 7,
    "lang": "",                   # "" = όπως το σύστημα / follow system, "el", "en"
    "sync_dir": "",               # φάκελος site/ του GitHub repo (π.χ. C:\...\SwitchShelf\site)
    "sync_key": "",               # κωδικός κρυπτογράφησης του library.enc.json (PBKDF2 + AES-256-GCM)
    "sync_auto": True,            # αυτόματο sync σε κάθε scan (μόνο αν έχει οριστεί sync_dir + sync_key)
    "sync_push": True,            # git add/commit/push μετά το sync
}


def load_settings():
    p = os.path.join(data_dir(), "settings.json")
    s = dict(DEFAULT_SETTINGS)
    try:
        with open(p, "r", encoding="utf-8") as f:
            s.update(json.load(f))
    except Exception:
        pass
    return s


def save_settings(s):
    p = os.path.join(data_dir(), "settings.json")
    with open(p, "w", encoding="utf-8") as f:
        json.dump(s, f, ensure_ascii=False, indent=2)


# --------------------------------------------------------------------------------------
# 1b. Γλώσσες / Languages (el / en)
# --------------------------------------------------------------------------------------
STR = {
 "el": {
  "db_fail": "⚠ Δεν ήταν δυνατή η λήψη της βάσης τίτλων: {e}", "db_names_only": "  Η σάρωση θα γίνει μόνο με τα ονόματα αρχείων.",
  "db_dl": "⬇ Λήψη βάσης τίτλων (titledb)… (μία φορά την εβδομάδα, ~180MB)", "db_reg": "  ✓ {reg}: +{n} τίτλοι",
  "db_ok": "✓ Βάση τίτλων ενημερώθηκε ({n} τίτλοι)", "read_fail": "  ⚠ Ανάγνωση απέτυχε: {fn} ({e})",
  "no_folder": "Ο φάκελος δεν βρέθηκε: {root}", "scanning": "🔎 Σάρωση {root} …",
  "m_misplaced": "Είναι {a} αλλά βρίσκεται σε φάκελο {b}", "m_nobase": "Υπάρχει Update/DLC αλλά λείπει το Base παιχνίδι",
  "m_dup_same": "Διπλό αρχείο – ίδιο με: {a}", "m_dup_diff": "Ίδιο παιχνίδι/έκδοση δύο φορές (διαφορετικό μέγεθος, έλεγξε) – και: {a}",
  "m_oldupd": "Παλιό update #{a} (έχεις και το #{b}) – μπορεί να σβηστεί", "m_unknown": "Δεν αναγνωρίστηκε (δεν βρέθηκε Title ID ούτε όνομα στη βάση)",
  "flag_nobase": "Λείπει το Base παιχνίδι",
  "done": "✓ Ολοκληρώθηκε σε {t:.1f}s · {g} παιχνίδια · {u} με update · {d} με DLC · {p} προβλήματα",
  "catalog_at": "🌐 Κατάλογος: {p}",
  "win_title": "Κατάλογος Nintendo Switch", "subtitle": "Κατάλογος των Nintendo Switch backups σου · Base / Update / DLC",
  "t_open": "Άνοιγμα", "t_exit": "Έξοδος",
  "step1": "① Διάλεξε τον φάκελο με τα παιχνίδια (π.χ. Z:\\).",
  "step2": "② Πάτα «Scan τώρα». Την πρώτη φορά κατεβαίνει η βάση τίτλων (λίγα λεπτά).",
  "step3": "③ Πάτα «Άνοιγμα καταλόγου». Με την αυτόματη παρακολούθηση, ό,τι νέο ρίχνεις μπαίνει μόνο του.",
  "folder": "📁 Φάκελος παιχνιδιών:", "change": "Αλλαγή…", "written_to": "🌐 Ο κατάλογος γράφεται στο:",
  "scan_now": "🔄  Scan τώρα", "open_cat": "🌐  Άνοιγμα καταλόγου", "upd_db": "⬇  Ενημέρωση βάσης τίτλων",
  "pdf_tip": "Αποθήκευση όλου του καταλόγου ως PDF (ανοίγει την εκτύπωση του browser)", "open_folder": "Άνοιγμα φακέλου καταλόγου",
  "s_games": "Παιχνίδια", "s_upd": "Με update", "s_old": "Παλιό update", "s_dlc": "Με DLC", "s_prob": "Προβλήματα", "s_size": "Σύνολο",
  "watch": "👁  Αυτόματη παρακολούθηση φακέλου – έλεγχος κάθε", "sec": " δευτ.",
  "autostart": "🚀  Εκκίνηση με τα Windows (κρυφά στο tray)", "to_tray": "🗕  Το «Χ» κρύβει την εφαρμογή στο tray (συνεχίζει να παρακολουθεί)",
  "ready": "Έτοιμο", "data": "Δεδομένα",
  "p_scan": "Σάρωση αρχείων", "p_covers": "Λήψη εξωφύλλων", "p_dl": "Λήψη",
  "autostart_set": "✓ Εκκίνηση με τα Windows: {v}", "yes": "ΝΑΙ", "no": "ΟΧΙ", "autostart_err": "⚠ Αυτόματη εκκίνηση: {e}",
  "error": "Σφάλμα", "last_scan": "Τελευταίο scan: {t}", "new_items": "🆕 Νέα/αλλαγμένα: {m}", "cat_updated": "Ο κατάλογος ενημερώθηκε: {m}",
  "w_scan": "👁 Εντοπίστηκαν αλλαγές στον φάκελο – αυτόματο scan", "w_wait": "👁 Αλλαγές στον φάκελο… περιμένω να ολοκληρωθεί η αντιγραφή",
  "no_cat": "Δεν υπάρχει ακόμα κατάλογος – πάτα «Scan τώρα».", "pdf_open": "📄 Άνοιξε η εκτύπωση στον browser – διάλεξε «Αποθήκευση ως PDF».",
  "still_tray": "Συνεχίζω να παρακολουθώ τον φάκελο από το tray.", "running": "Το {app} τρέχει ήδη (δες το εικονίδιο στο tray).",
  "win_only": "Μόνο σε Windows", "lang_changed": "✓ Γλώσσα: Ελληνικά",
  "rl_dl": "⬇ Λήψη καταλόγου RomSlab…", "rl_ok": "✓ RomSlab: {n} παιχνίδια διαθέσιμα", "rl_fail": "⚠ RomSlab: {e}",
  "rl_empty": "ο κατάλογος RomSlab ήταν κενός ({n})",
  "rl_page_ok": "🌐 Σελίδα RomSlab: {p} ({n} παιχνίδια)", "rl_page_fail": "⚠ Σελίδα RomSlab: {e}",
  "open_rl": "🌐  RomSlab", "rl_no_cat": "Δεν υπάρχει ακόμα σελίδα RomSlab – πάτα «Scan τώρα».",
  "sync_nokey": "⚠ Sync: λείπει sync_key – βάλε κωδικό για κρυπτογράφηση.", "sync_fail": "⚠ Sync: {e}",
  "sync_ok": "☁ Sync: γράφτηκε το {fn} ({n} bytes)", "sync_same": "☁ GitHub: ήδη ενημερωμένο",
  "sync_push_ok": "☁ GitHub: pushed ({m})", "sync_push_fail": "⚠ GitHub push: {e}",
  "sync_nogit": "⚠ Sync: δεν βρέθηκε git repo στο {p}", "sync_nodata": "⚠ Sync: δεν υπάρχει data.json – τρέξε πρώτα scan.",
  "dl_selenium": "⬇ Προετοιμασία αυτόματης λήψης (εγκατάσταση selenium)…", "dl_opening": "🌐 Άνοιγμα σελίδας λήψης…",
  "dl_browser": "🌐 Αυτόματη λήψη: έλεγχος Cloudflare στον browser… (αν χρειαστεί, πάτα «Verify you are human»)",
  "dl_done": "✓ Η λήψη ολοκληρώθηκε: {name}", "dl_fail": "⚠ Η λήψη απέτυχε: {e}",
  "dl_manual": "🌐 Άνοιγμα σελίδας στον browser για χειροκίνητη λήψη: {url}",
  "dl_err_continue": "Το κουμπί Continue δεν εμφανίστηκε", "dl_err_check": "Ο έλεγχος Cloudflare δεν ολοκληρώθηκε", "dl_err_file": "Το αρχείο δεν κατέβηκε",
 },
 "en": {
  "db_fail": "⚠ Could not download the title database: {e}", "db_names_only": "  Scanning will use file names only.",
  "db_dl": "⬇ Downloading title database (titledb)… (once a week, ~180MB)", "db_reg": "  ✓ {reg}: +{n} titles",
  "db_ok": "✓ Title database updated ({n} titles)", "read_fail": "  ⚠ Could not read: {fn} ({e})",
  "no_folder": "Folder not found: {root}", "scanning": "🔎 Scanning {root} …",
  "m_misplaced": "It is {a} but sits in a {b} folder", "m_nobase": "Update/DLC present but the Base game is missing",
  "m_dup_same": "Duplicate file – same as: {a}", "m_dup_diff": "Same game/version twice (different size, please check) – also: {a}",
  "m_oldupd": "Old update #{a} (you also have #{b}) – can be deleted", "m_unknown": "Not recognised (no Title ID and no name match in the database)",
  "flag_nobase": "Base game missing",
  "done": "✓ Done in {t:.1f}s · {g} games · {u} with update · {d} with DLC · {p} problems",
  "catalog_at": "🌐 Catalog: {p}",
  "win_title": "Nintendo Switch catalog", "subtitle": "A catalog of your Nintendo Switch backups · Base / Update / DLC",
  "t_open": "Open", "t_exit": "Exit",
  "step1": "① Choose the folder with your games (e.g. Z:\\).",
  "step2": "② Press “Scan now”. The first time, the title database is downloaded (a few minutes).",
  "step3": "③ Press “Open catalog”. With auto-watch on, anything new you drop in is added automatically.",
  "folder": "📁 Games folder:", "change": "Change…", "written_to": "🌐 Catalog is written to:",
  "scan_now": "🔄  Scan now", "open_cat": "🌐  Open catalog", "upd_db": "⬇  Update title database",
  "pdf_tip": "Save the whole catalog as PDF (opens the browser's print dialog)", "open_folder": "Open catalog folder",
  "s_games": "Games", "s_upd": "With update", "s_old": "Old update", "s_dlc": "With DLC", "s_prob": "Problems", "s_size": "Total",
  "watch": "👁  Auto-watch folder – check every", "sec": " sec",
  "autostart": "🚀  Start with Windows (hidden in tray)", "to_tray": "🗕  “X” hides the app to the tray (keeps watching)",
  "ready": "Ready", "data": "Data",
  "p_scan": "Scanning files", "p_covers": "Downloading covers", "p_dl": "Downloading",
  "autostart_set": "✓ Start with Windows: {v}", "yes": "YES", "no": "NO", "autostart_err": "⚠ Autostart: {e}",
  "error": "Error", "last_scan": "Last scan: {t}", "new_items": "🆕 New/changed: {m}", "cat_updated": "Catalog updated: {m}",
  "w_scan": "👁 Folder changes detected – auto scan", "w_wait": "👁 Folder changing… waiting for the copy to finish",
  "no_cat": "No catalog yet – press “Scan now”.", "pdf_open": "📄 Print dialog opened in the browser – choose “Save as PDF”.",
  "still_tray": "Still watching the folder from the tray.", "running": "{app} is already running (see the tray icon).",
  "win_only": "Windows only", "lang_changed": "✓ Language: English",
  "rl_dl": "⬇ Downloading RomSlab index…", "rl_ok": "✓ RomSlab: {n} games available", "rl_fail": "⚠ RomSlab: {e}",
  "rl_empty": "the RomSlab index was empty ({n})",
  "rl_page_ok": "🌐 RomSlab page: {p} ({n} games)", "rl_page_fail": "⚠ RomSlab page: {e}",
  "open_rl": "🌐  RomSlab", "rl_no_cat": "No RomSlab page yet – press “Scan now”.",
  "sync_nokey": "⚠ Sync: sync_key is missing – set a password for encryption.", "sync_fail": "⚠ Sync: {e}",
  "sync_ok": "☁ Sync: wrote {fn} ({n} bytes)", "sync_same": "☁ GitHub: already up to date",
  "sync_push_ok": "☁ GitHub: pushed ({m})", "sync_push_fail": "⚠ GitHub push: {e}",
  "sync_nogit": "⚠ Sync: no git repo found at {p}", "sync_nodata": "⚠ Sync: data.json not found – run a scan first.",
  "dl_selenium": "⬇ Preparing automatic download (installing selenium)…", "dl_opening": "🌐 Opening download page…",
  "dl_browser": "🌐 Auto download: Cloudflare check in the browser… (if asked, click “Verify you are human”)",
  "dl_done": "✓ Download finished: {name}", "dl_fail": "⚠ Download failed: {e}",
  "dl_manual": "🌐 Opened the page in your browser for a manual download: {url}",
  "dl_err_continue": "The Continue button never appeared", "dl_err_check": "The Cloudflare check did not complete", "dl_err_file": "The file did not download",
 },
}
LANG = "en"


def tr(key, **kw):
    s = STR.get(LANG, STR["en"]).get(key) or STR["en"].get(key, key)
    return s.format(**kw) if kw else s


def system_lang():
    try:
        if os.name == "nt":
            import ctypes
            if ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF == 0x08:   # LANG_GREEK
                return "el"
            return "en"
        import locale
        loc = locale.getlocale()[0] or os.environ.get("LANG", "")
        return "el" if loc.lower().startswith("el") else "en"
    except Exception:
        return "en"


def set_lang(code):
    global LANG
    LANG = code if code in STR else system_lang()



def out_dir_for(settings):
    if settings.get("out_dir"):
        return settings["out_dir"]
    return os.path.join(settings["root"], "_" + APP_NAME)


# --------------------------------------------------------------------------------------
# 2. Βοηθητικά Title ID
# --------------------------------------------------------------------------------------
HEX16 = re.compile(r"(?<![0-9A-Fa-f])(0100[0-9A-Fa-f]{12})(?![0-9A-Fa-f])")


def tid_kind(tid):
    x = int(tid, 16)
    low = x & 0xFFF
    if low == 0x800:
        return "upd"
    if low == 0 and not (x >> 12) & 1:
        return "base"
    return "dlc"


def base_of(tid):
    x = int(tid, 16)
    k = tid_kind(tid)
    if k == "upd":
        x &= ~0xFFF
    elif k == "dlc":
        x = (x - 0x1000) & ~0xFFF
    return "%016X" % x


def vnum(v):
    try:
        return int(v) // 65536
    except Exception:
        return 0


def strip_tm(s):
    return re.sub(r"[™®©]", "", s or "").strip()


SW2 = re.compile(r"\s*[–—-]\s*Nintendo Switch(?:™)?\s*2 Edition.*$", re.I)


def display_name(s):
    s = strip_tm(s)
    s = SW2.sub("", s)
    return s.strip()


def norm(s):
    s = strip_tm(s or "")
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = s.lower().replace("&", " and ").replace("’", "'")
    s = re.sub(r"['`]", "", s)
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return " ".join(s.split())


JUNK = re.compile(r"\b(switch|nsp|nsz|xci|xcz|base game|base|update|upd|dlc|romslab|gamespack|net|com|org|"
                  r"eshop|usa|us|eur|europe|jp|gb|app|v\d[\w.]*|\d+(?:\.\d+)+)\b", re.I)


def clean_filename(fn):
    s = os.path.splitext(os.path.basename(fn))[0]
    s = re.sub(r"^(sxs|v)-", "", s, flags=re.I)
    s = re.sub(r"\[[^\]]*\]?|\([^)]*\)", " ", s)
    s = s.replace("_", " ").replace(".", " ")
    s = JUNK.sub(" ", s)
    s = re.sub(r"(?<=[a-z])\d$", "", s.strip(), flags=re.I)   # "Horizons1" -> "Horizons"
    return " ".join(s.split())


# --------------------------------------------------------------------------------------
# 3. Ανάγνωση αρχείων (PFS0 / XCI)
# --------------------------------------------------------------------------------------
RE_TYPE = re.compile(r"<Type>(\w+)</Type>")
RE_ID = re.compile(r"<Id>0x([0-9a-fA-F]{16})</Id>")
RE_VER = re.compile(r"<Version>(\d+)</Version>")
CNMT_TYPES = {"Application": "base", "Patch": "upd", "AddOnContent": "dlc"}


def probe_pfs0(path):
    """Διαβάζει την κεφαλίδα NSP/NSZ και επιστρέφει (tid, kind, version, source) ή None."""
    with open(path, "rb") as f:
        h = f.read(16)
        if len(h) < 16 or h[:4] != b"PFS0":
            return None
        n, st = struct.unpack("<II", h[4:12])
        if n == 0 or n > 2000 or st > 1 << 20:
            return None
        ent = f.read(n * 24)
        strt = f.read(st)
        data0 = 16 + n * 24 + st
        names = []
        for i in range(n):
            off, sz, no = struct.unpack("<QQI", ent[i * 24:i * 24 + 20])
            end = strt.find(b"\0", no)
            nm = strt[no:end if end >= 0 else None].decode("utf-8", "replace")
            names.append((nm, off, sz))
        for nm, off, sz in names:
            if nm.lower().endswith(".cnmt.xml") and sz < 200000:
                f.seek(data0 + off)
                x = f.read(sz).decode("utf-8", "replace")
                mt, mi, mv = RE_TYPE.search(x), RE_ID.search(x), RE_VER.search(x)
                if mt and mi:
                    kind = CNMT_TYPES.get(mt.group(1)) or tid_kind(mi.group(1))
                    return mi.group(1).upper(), kind, int(mv.group(1)) if mv else 0, "cnmt"
        for nm, off, sz in names:
            m = re.match(r"^([0-9a-fA-F]{32})\.tik$", nm)
            if m:
                tid = m.group(1)[:16].upper()
                return tid, tid_kind(tid), None, "tik"
    return None


def version_from_name(fn):
    for pat in (r"\[v(\d+)\]?", r"\bv(\d{5,})\b", r"[\[\s](\d{5,10})[\]\s]"):
        for m in re.finditer(pat, fn, re.I):
            v = int(m.group(1))
            if v % 65536 == 0:
                return v
    m = re.search(r"\[v0\]|\[0\]", fn)
    return 0 if m else None


def folder_hint(relpath):
    parts = [p.lower() for p in re.split(r"[\\/]", relpath)[:-1]]
    for p in parts:
        if "dlc" in p:
            return "dlc"
        if "update" in p or re.search(r"\bupd\b", p):
            return "upd"
        if "base" in p:
            return "base"
    return None


def name_hint(fn):
    l = fn.lower()
    if re.search(r"\bdlc\b|_dlc|dlc[_\]\)]", l):
        return "dlc"
    if re.search(r"update|\[upd\]|\bupd\b", l):
        return "upd"
    return None


# --------------------------------------------------------------------------------------
# 4. Βάση τίτλων (titledb)
# --------------------------------------------------------------------------------------
TDB_URL = "https://raw.githubusercontent.com/blawar/titledb/master/"
TDB_REGIONS = ["US.en.json", "GB.en.json"]


def http_get(url, progress=None, label=""):
    req = urllib.request.Request(url, headers={"User-Agent": f"{APP_NAME}/{APP_VERSION}",
                                               "Accept-Encoding": "gzip"})
    with urllib.request.urlopen(req, timeout=60) as r:
        total = int(r.headers.get("Content-Length") or 0)
        enc = r.headers.get("Content-Encoding", "")
        buf = bytearray()
        while True:
            chunk = r.read(1 << 16)
            if not chunk:
                break
            buf += chunk
            if progress:
                progress(label, len(buf), total)
        data = bytes(buf)
        if enc == "gzip" or data[:2] == b"\x1f\x8b":
            data = gzip.decompress(data)
        return data


class TitleDB:
    def __init__(self, log=print, progress=None):
        self.log = log
        self.progress = progress
        self.dir = data_dir()
        self.idx_path = os.path.join(self.dir, "titledb_index.json")
        self.ver_path = os.path.join(self.dir, "titledb_versions.json")
        self.titles, self.versions = {}, {}
        self.name_index, self.name_keys, self.dlc_by_base = {}, [], {}

    def age_days(self):
        try:
            return (time.time() - os.path.getmtime(self.idx_path)) / 86400
        except OSError:
            return None

    def ensure(self, max_age_days=7, force=False):
        age = self.age_days()
        if force or age is None or age > max_age_days:
            try:
                self.download()
            except Exception as e:
                self.log(tr("db_fail", e=e))
                if age is None:
                    self.log(tr("db_names_only"))
        self.load()

    def download(self):
        self.log(tr("db_dl"))
        merged = {}

        def better(a, b):  # True αν το b είναι καλύτερο από το a
            def score(e):
                n = e.get("name") or ""
                bad = 1 if re.search(r"Switch(?:™)?\s*2 Edition|Upgrade Pack", n, re.I) else 0
                return (bad, 0 if e.get("iconUrl") else 1, e.get("releaseDate") or 99999999)
            return score(b) < score(a)

        for reg in TDB_REGIONS:
            raw = http_get(TDB_URL + reg, self.progress, reg)
            d = json.loads(raw)
            n_before = len(merged)
            for e in d.values():
                tid = (e.get("id") or "").upper()
                if not HEX16.fullmatch(tid or ""):
                    continue
                if tid in merged and not better(merged[tid], e):
                    cur = merged[tid]
                    for k in ("iconUrl", "bannerUrl", "description", "publisher", "screenshots"):
                        if not cur.get(k) and e.get(k):
                            cur[k] = e[k]
                    continue
                merged[tid] = {
                    "name": e.get("name"), "publisher": e.get("publisher"), "developer": e.get("developer"),
                    "releaseDate": e.get("releaseDate"), "category": e.get("category") or [],
                    "iconUrl": e.get("iconUrl"), "bannerUrl": e.get("bannerUrl"),
                    "screenshots": (e.get("screenshots") or [])[:6], "description": e.get("description"),
                    "numberOfPlayers": e.get("numberOfPlayers"), "size": e.get("size"),
                    "languages": sorted(set(e.get("languages") or [])), "rating": e.get("ratingContent") or [],
                    "intro": e.get("intro"),
                }
            self.log(tr("db_reg", reg=reg, n=len(merged) - n_before))
            del d, raw
        vers = json.loads(http_get(TDB_URL + "versions.json", self.progress, "versions.json"))
        with open(self.idx_path + ".tmp", "w", encoding="utf-8") as f:
            json.dump(merged, f, ensure_ascii=False, separators=(",", ":"))
        os.replace(self.idx_path + ".tmp", self.idx_path)
        with open(self.ver_path, "w", encoding="utf-8") as f:
            json.dump(vers, f, separators=(",", ":"))
        self.log(tr("db_ok", n=len(merged)))

    def load(self):
        try:
            with open(self.idx_path, "r", encoding="utf-8") as f:
                self.titles = json.load(f)
            with open(self.ver_path, "r", encoding="utf-8") as f:
                self.versions = {k.upper(): v for k, v in json.load(f).items()}
        except Exception:
            self.titles, self.versions = {}, {}
        self.name_index, self.dlc_by_base = {}, {}
        for tid, e in self.titles.items():
            k = tid_kind(tid)
            if k == "base":
                for nm in {e.get("name") or "", display_name(e.get("name") or "")}:
                    n = norm(nm)
                    if n and (n not in self.name_index or "2 edition" in norm(self.titles[self.name_index[n]].get("name") or "")):
                        self.name_index[n] = tid
            elif k == "dlc":
                self.dlc_by_base.setdefault(base_of(tid), []).append(tid)
        self.name_keys = list(self.name_index.keys())

    def match_name(self, text):
        n = norm(text)
        if not n:
            return None
        if n in self.name_index:
            return self.name_index[n]
        best = difflib.get_close_matches(n, self.name_keys, n=1, cutoff=0.86)
        if best:
            return self.name_index[best[0]]
        cands = [k for k in self.name_keys if len(k) >= 6 and (k.startswith(n + " ") or n.startswith(k + " "))]
        if cands:
            cands.sort(key=lambda k: -len(k))
            return self.name_index[cands[0]]
        return None

    def latest_version(self, base_tid):
        v = self.versions.get(base_tid)
        if not v:
            return None, None
        mx = max(int(k) for k in v)
        return mx, v.get(str(mx))

    def version_date(self, base_tid, ver):
        return (self.versions.get(base_tid) or {}).get(str(ver))


# --------------------------------------------------------------------------------------
# 4b. RomsLab (κατάλογος παιχνιδιών + σύνδεσμοι λήψης)
# --------------------------------------------------------------------------------------
ROMSLAB = "https://romslab.com"
ROMSLAB_INDEX_URL = ROMSLAB + "/games-index-1/"
ROMSLAB_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
              "Chrome/124.0 Safari/537.36")
RE_RL_ITEM = re.compile(r'<li>\s*<a\s+href="(/[^"]+/)"[^>]*>(.*?)</a>\s*</li>', re.S)
RE_RL_BTNS = re.compile(r'<div class="btns">(.*?)</div>', re.S)
RE_RL_A = re.compile(r'<a\b[^>]*href="([^"]+)"[^>]*>(.*?)</a>', re.S)


def roms_title_key(s):
    """Κανονικοποίηση τίτλου για ταίριασμα με τη RomSlab (χωρίς Switch/NSP/Free Download κ.λπ.)."""
    s = strip_tm(s or "")
    s = re.sub(r"(?i)\s*\+\s*(?:update|upd|dlcs?|all|bundle).*$", " ", s)
    s = re.sub(r"(?i)\b(?:switch(?:\s*2)?|nsp|nsz|xci|xcz|free\s+download|romslab)\b", " ", s)
    s = re.sub(r"(?i)\((?:demo|usa|eur|europe|us|jp|beta)\)", " ", s)
    return norm(s)


def romslab_display(raw):
    """Καθαρός τίτλος για εμφάνιση από τον τίτλο της RomSlab (χωρίς «Switch NSP Free Download» κ.λπ.)."""
    s = _html.unescape(re.sub(r"<[^>]+>", " ", raw or ""))
    s = " ".join(s.split())
    m = re.search(r"(\s*[\(\[]\s*(?:demo|beta|early access|update|dlc[^\)\]]*)\s*[\)\]])\s*$", s, re.I)
    tail = m.group(1) if m else ""
    head = s[:m.start()] if m else s
    pats = (
        r"(?i)\s*(?:[-–—:|]\s*)?(?:switch(?:\s*2)?(?:\s+(?:nsp|nps|nsz|xci|xcz|nup))?|ps5(?:\s+pkg)?|nsp|nps|nsz|xci|xcz|nup)(?:\s*\+\s*(?:update|upd|dlcs?))?\s*(?:free[e]?\s*)?downl\w*\s*$",
        r"(?i)\s*(?:free[e]?\s*)?downl\w*\s+(?:switch(?:\s*2)?(?:\s+(?:nsp|nps|nsz|xci|xcz|nup))?|ps5(?:\s+pkg)?)\s*$",
        r"(?i)\s*(?:[-–—:|]\s*)?(?:switch(?:\s*2)?\s+(?:nsp|nps|nsz|xci|xcz|nup)|ps5\s+pkg)\s*$",
        r"(?i)\s*(?:free[e]?\s*)?downl\w*\s*$",
    )
    for _ in range(3):
        old = head
        for p in pats:
            head = re.sub(p, "", head).strip()
        if head == old:
            break
    head = head.strip(" -–—:|") or s
    return (head + tail).strip()


def romslab_platform(raw, href=""):
    """Πλατφόρμα / μορφή από τον τίτλο ή το URL της RomSlab (nsp, xci, nsz, switch2, ps5, pc, xbox, sw, other)."""
    s = _html.unescape(re.sub(r"<[^>]+>", " ", raw or "")) + " " + (href or "")
    s = " " + " ".join(s.lower().replace("-", " ").replace("_", " ").split()) + " "
    fmt = None
    for t in ("nup", "nsp", "nps", "nsz", "xci", "xcz"):
        if re.search(r"\b" + t + r"\b", s):
            fmt = t
            break
    if re.search(r"\bps5\b|playstation 5", s):
        return "ps5"
    if re.search(r"\bps4\b|playstation 4", s):
        return "ps4"
    if re.search(r"\bxbox\b", s):
        return "xbox"
    if fmt == "nup":
        return "switch2"
    if fmt in ("nsp", "nps", "nsz", "xci", "xcz"):
        return "nsp" if fmt == "nps" else fmt
    if re.search(r"\bfor pc\b|\bpc version\b|\bwindows\b", s):
        return "pc"
    if re.search(r"\bswitch\s*2\b", s):
        return "switch2"
    if re.search(r"\bswitch\b|\bswicth\b", s):
        return "sw"
    if re.search(r"\bpc\b", s):
        return "pc"
    return "other"


class RomsLab:
    def __init__(self, log=print, progress=None):
        self.log, self.progress = log, progress
        self.dir = data_dir()
        self.idx_path = os.path.join(self.dir, "romslab_index.json")
        self.links_path = os.path.join(self.dir, "romslab_links.json")
        self.by_key, self.keys, self.items, self._links = {}, [], [], {}
        self._has_items = False

    def age_days(self):
        try:
            return (time.time() - os.path.getmtime(self.idx_path)) / 86400
        except OSError:
            return None

    def ensure(self, max_age_days=7, force=False):
        age = self.age_days()
        tried = False
        if force or age is None or age > max_age_days:
            tried = True
            try:
                self.download()
            except Exception as e:
                self.log(tr("rl_fail", e=e))
        self.load()
        if not self._has_items and age is not None and not tried:
            # παλιά έκδοση cache χωρίς λίστα τίτλων -> μία ανανέωση
            try:
                self.download()
                self.load()
            except Exception as e:
                self.log(tr("rl_fail", e=e))

    def download(self):
        self.log(tr("rl_dl"))
        raw = http_get(ROMSLAB_INDEX_URL, self.progress, "romslab")
        html = raw.decode("utf-8", "replace")
        titles = {}   # key -> (url, num, display_title)
        for m in RE_RL_ITEM.finditer(html):
            href, text = m.group(1), _html.unescape(re.sub(r"<[^>]+>", "", m.group(2)))
            if not text.strip() or "games-index" in href:
                continue
            k = roms_title_key(text)
            if not k:
                continue
            sm = re.search(r"-(\d+)/$", href)          # ίδιος τίτλος με -2, -3… = νεότερη επανανάρτηση
            num = int(sm.group(1)) if sm else 0
            if k not in titles or num > titles[k][1]:
                titles[k] = (ROMSLAB + href, num, romslab_display(text), romslab_platform(text, href))
        items = [{"key": k, "title": v[2] or v[0], "url": v[0], "plat": v[3]} for k, v in titles.items()]
        items.sort(key=lambda it: norm(it["title"]))
        titles = {k: v[0] for k, v in titles.items()}
        if len(titles) < 100:
            raise RuntimeError(tr("rl_empty", n=len(titles)))
        with open(self.idx_path + ".tmp", "w", encoding="utf-8") as f:
            json.dump({"updated": int(time.time()), "titles": titles, "items": items}, f, ensure_ascii=False)
        os.replace(self.idx_path + ".tmp", self.idx_path)
        self.log(tr("rl_ok", n=len(titles)))

    def load(self):
        data = {}
        try:
            with open(self.idx_path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception:
            data = {}
        self.by_key = data.get("titles", {})
        self.keys = list(self.by_key.keys())
        if data.get("items"):
            self.items = data["items"]
            for it in self.items:
                if not it.get("plat"):
                    it["plat"] = romslab_platform(it.get("title"), it.get("url"))
            self._has_items = True
        else:
            # συμβατότητα με παλιό cache: προσωρινοί τίτλοι από τα κλειδιά
            self.items = [{"key": k, "title": romslab_display(k), "url": u, "plat": romslab_platform(k, u)}
                          for k, u in self.by_key.items()]
            self._has_items = False

    def match(self, name):
        if not self.by_key:
            return None
        k = roms_title_key(name)
        if not k:
            return None
        for q in (k, k[4:] if k.startswith("the ") else None):
            if not q:
                continue
            if q in self.by_key:
                return self.by_key[q]
            if len(q) >= 5:
                c = difflib.get_close_matches(q, self.keys, n=1, cutoff=0.9)
                if c:
                    return self.by_key[c[0]]
        return None

    def links(self, page_url):
        """Επιστρέφει τους συνδέσμους λήψης (Base/Update/DLC/Mirror) από τη σελίδα της RomSlab."""
        if not page_url.startswith(ROMSLAB + "/"):
            return []
        try:
            with open(self.links_path, "r", encoding="utf-8") as f:
                self._links = json.load(f)
        except Exception:
            self._links = {}
        ent = self._links.get(page_url)
        if ent and time.time() - ent.get("t", 0) < 3 * 86400:
            return ent.get("links", [])
        req = urllib.request.Request(page_url, headers={"User-Agent": ROMSLAB_UA})
        with urllib.request.urlopen(req, timeout=45) as r:
            html = r.read().decode("utf-8", "replace")
        out = []
        m = RE_RL_BTNS.search(html)
        if m:
            for a in RE_RL_A.finditer(m.group(1)):
                url = _html.unescape(a.group(1).strip())
                label = " ".join(_html.unescape(re.sub(r"<[^>]+>", " ", a.group(2))).split())
                if not url.startswith("http") or "discord.gg" in url or "discord.com" in url:
                    continue
                low = label.lower()
                if "download here" in low or low.startswith("base") or "base game" in low:
                    kind = "base"
                elif "update" in low:
                    kind = "upd"
                elif "dlc" in low:
                    kind = "dlc"
                elif "mirror" in low:
                    kind = "mirror"
                else:
                    kind = "other"
                out.append({"label": label or kind, "kind": kind, "url": url,
                            "host": urllib.parse.urlparse(url).netloc.lower().replace("www.", "")})
        self._links[page_url] = {"t": int(time.time()), "links": out}
        try:
            with open(self.links_path, "w", encoding="utf-8") as f:
                json.dump(self._links, f, ensure_ascii=False)
        except Exception:
            pass
        return out


def encrypt_feed(payload, password, iterations=200000):
    """Κρυπτογράφηση (PBKDF2-SHA256 + AES-256-GCM) συμβατή με WebCrypto της σελίδας."""
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    salt, nonce = os.urandom(16), os.urandom(12)
    key = hashlib.pbkdf2_hmac("sha256", str(password).encode("utf-8"), salt, iterations, dklen=32)
    pt = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    ct = AESGCM(key).encrypt(nonce, pt, b"SwitchShelfLibrary")
    b64 = lambda b: base64.b64encode(b).decode("ascii")
    return {"v": 1, "alg": "AES-256-GCM", "kdf": "PBKDF2-SHA256", "iter": iterations, "aad": "SwitchShelfLibrary",
            "salt": b64(salt), "nonce": b64(nonce), "data": b64(ct), "generated": int(time.time()),
            "app": APP_NAME, "version": APP_VERSION}


def sync_library(settings, result, log=print, out=None):
    """Γράφει το κρυπτογραφημένο library.enc.json + τη δημόσια σελίδα στον φάκελο sync_dir και (προαιρετικά) κάνει git push."""
    sync_dir = (settings.get("sync_dir") or "").strip()
    key = (settings.get("sync_key") or "").strip()
    if not sync_dir:
        return False
    if not key:
        log(tr("sync_nokey"))
        return False
    sync_dir = os.path.abspath(sync_dir)
    os.makedirs(sync_dir, exist_ok=True)
    out = out or out_dir_for(settings)
    payload = json.loads(json.dumps(result, ensure_ascii=False))
    for g in payload.get("games", []):
        g["icon"] = None          # στο live site χρησιμοποιούνται οι remote εικόνες της titledb
    feed = os.path.join(sync_dir, "library.enc.json")
    with open(feed + ".tmp", "w", encoding="utf-8") as f:
        json.dump(encrypt_feed(payload, key), f, ensure_ascii=False, separators=(",", ":"))
    os.replace(feed + ".tmp", feed)
    log(tr("sync_ok", fn="library.enc.json", n=os.path.getsize(feed)))
    for name in ("index.html", "romslab.html", "romslab-data.js"):
        src = os.path.join(out, name)
        if os.path.exists(src):
            shutil.copy2(src, os.path.join(sync_dir, name))
    with open(os.path.join(sync_dir, "data.js"), "w", encoding="utf-8") as f:
        f.write("window.SWITCH_DATA = null;\n")
    # δημόσιο cache με όσους συνδέσμους λήψης έχουν ήδη βρεθεί από την εφαρμογή
    try:
        with open(os.path.join(data_dir(), "romslab_links.json"), "r", encoding="utf-8") as f:
            lj = json.load(f)
        pub = {u: (v.get("links") or []) for u, v in lj.items() if isinstance(v, dict)}
    except Exception:
        pub = None
    lp = os.path.join(sync_dir, "romslab-links.json")
    if pub is not None:
        with open(lp + ".tmp", "w", encoding="utf-8") as f:
            json.dump(pub, f, ensure_ascii=False, separators=(",", ":"))
        os.replace(lp + ".tmp", lp)
    elif not os.path.exists(lp):
        with open(lp, "w", encoding="utf-8") as f:
            f.write("{}")
    stale = os.path.join(sync_dir, "data.json")
    if os.path.exists(stale):
        try:
            os.remove(stale)
        except OSError:
            pass
    if not settings.get("sync_push", True):
        return True
    repo = None
    for root in (sync_dir, os.path.dirname(sync_dir), os.path.dirname(os.path.dirname(sync_dir))):
        if os.path.isdir(os.path.join(root, ".git")):
            repo = root
            break
    if not repo:
        log(tr("sync_nogit", p=sync_dir))
        return True
    rel = os.path.relpath(sync_dir, repo).replace("\\", "/")
    flags = 0x08000000 if os.name == "nt" else 0
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0")

    def git(*args):
        return subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=300, creationflags=flags, env=env)
    try:
        git("add", "-A", "--", rel)
        st = git("status", "--porcelain", "--", rel)
        if not (st.stdout or "").strip():
            log(tr("sync_same"))
            return True
        msg = f"Sync library feed ({time.strftime('%Y-%m-%d %H:%M')})"
        c = git("commit", "-m", msg)
        if c.returncode != 0:
            log(tr("sync_push_fail", e=(c.stderr or c.stdout or "").strip()[-300:]))
            return False
        p = git("push")
        if p.returncode != 0:
            log(tr("sync_push_fail", e=(p.stderr or p.stdout or "").strip()[-300:]))
            return False
        log(tr("sync_push_ok", m=msg))
        return True
    except Exception as e:
        log(tr("sync_push_fail", e=e))
        return False


def build_romslab_data(db, roms, local_games):
    """Φτιάχνει τα δεδομένα της ξεχωριστής σελίδας RomSlab (χωρίς να αγγίζει τα παιχνίδια του χρήστη)."""
    local_by_id = {g.get("id"): g for g in (local_games or []) if g.get("id")}

    # γρήγορο ταίριασμα τίτλων RomSlab -> titledb (base τίτλοι)
    idx, score = {}, {}
    for tid, e in (db.titles or {}).items():
        if tid_kind(tid) != "base":
            continue
        nm = e.get("name") or ""
        sc = (1 if re.search(r"Switch(?:™)?\s*2 Edition|Upgrade Pack", nm, re.I) else 0,
              0 if e.get("iconUrl") else 1, 0 if e.get("releaseDate") else 1)
        for n in {nm, display_name(nm)}:
            k = roms_title_key(n)
            if not k:
                continue
            if k not in idx or sc < score[k]:
                idx[k] = tid
                score[k] = sc
    inv = {}
    for k in idx:
        for w in k.split():
            if len(w) >= 4:
                inv.setdefault(w, []).append(k)

    def match(k):
        if not k:
            return None
        for q in (k, k[4:] if k.startswith("the ") else None):
            if q and q in idx:
                return idx[q]
        q = k[4:] if k.startswith("the ") else k
        cand = set()
        for w in sorted((w for w in q.split() if len(w) >= 4), key=len, reverse=True):
            cand.update(inv.get(w, ()))
        if cand:
            c = difflib.get_close_matches(q, cand, n=1, cutoff=0.9)
            if c:
                return idx[c[0]]
        return None

    out = []
    for it in (roms.items or []):
        k = it.get("key") or roms_title_key(it.get("title"))
        url = it.get("url") or roms.by_key.get(k) or ""
        if not url:
            continue
        tid = match(k)
        e = (db.titles or {}).get(tid) if tid else None
        loc = local_by_id.get(tid) if tid else None
        if e and e.get("name"):
            name = display_name(e.get("name")) or it.get("title") or k
        else:
            name = romslab_display(it.get("title") or "") or k
            tid, e = None, None
        rec = {"n": name, "u": url, "pf": it.get("plat") or romslab_platform(it.get("title"), url)}
        if tid:
            rec["id"] = tid
            for key, src in (("p", "publisher"), ("d", "developer"), ("r", "releaseDate"), ("c", "category"),
                             ("pl", "numberOfPlayers"), ("l", "languages"), ("b", "bannerUrl"), ("ir", "iconUrl")):
                v = e.get(src)
                if v:
                    rec[key] = v
            desc = e.get("description")
            if desc:
                rec["ds"] = desc[:1800]
            intro = e.get("intro")
            if intro:
                rec["in"] = intro
            shots = (e.get("screenshots") or [])[:4]
            if shots:
                rec["sh"] = shots
            size = e.get("size")
            if size:
                rec["s"] = size
        out.append(rec)
    out.sort(key=lambda x: norm(x["n"]))
    return {"app": APP_NAME, "version": APP_VERSION, "credit": APP_CREDIT, "team": APP_TEAM, "lang": LANG,
            "generated": int(time.time()), "source": ROMSLAB_INDEX_URL,
            "stats": {"total": len(out), "matched": sum(1 for x in out if x.get("id")),
                      "withIcon": sum(1 for x in out if x.get("ir"))},
            "games": out}


# --------------------------------------------------------------------------------------
# 5. Σάρωση
# --------------------------------------------------------------------------------------
EXTS = {".nsp", ".nsz", ".xci", ".xcz"}


def list_files(root):
    out = []
    for dp, dns, fns in os.walk(root):
        dns[:] = [d for d in dns if not d.startswith((".", "_", "#", "@")) and d.lower() != "$recycle.bin"]
        for fn in fns:
            if os.path.splitext(fn)[1].lower() in EXTS:
                p = os.path.join(dp, fn)
                try:
                    st = os.stat(p)
                except OSError:
                    continue
                out.append((p, st.st_size, int(st.st_mtime), int(getattr(st, "st_ctime", st.st_mtime))))
    return out


def signature(root):
    try:
        return tuple(sorted((p, s, m) for p, s, m, c in list_files(root)))
    except Exception:
        return None


class Scanner:
    def __init__(self, settings, log=print, progress=None, db=None):
        self.s = settings
        self.log = log
        self.progress = progress
        self.db = db or TitleDB(log, progress)
        self.roms = None
        self.cache_path = os.path.join(data_dir(), "probe_cache.json")
        self.state_path = os.path.join(data_dir(), "state.json")

    def _load(self, p):
        try:
            with open(p, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}

    def _save(self, p, d):
        with open(p, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False)

    # ---- αναγνώριση ενός αρχείου
    def identify(self, path, rel, size, mtime, cache):
        key = f"2|{rel}|{size}|{mtime}"
        self._used.add(key)
        fn = os.path.basename(path)
        ext = os.path.splitext(fn)[1].lower()
        info = {"tid": None, "kind": None, "ver": None, "src": None}
        if key in cache:
            info.update(cache[key])
        elif ext in (".nsp", ".nsz"):
            try:
                r = probe_pfs0(path)
                if r:
                    info.update(tid=r[0], kind=r[1], ver=r[2], src=r[3])
                cache[key] = dict(info)
            except Exception as e:
                self.log(tr("read_fail", fn=fn, e=e))
        if not info["tid"]:
            m = HEX16.search(fn)
            if m:
                tid = m.group(1).upper()
                info.update(tid=tid, kind=tid_kind(tid), src="file")
        if info["ver"] is None:
            info["ver"] = version_from_name(fn)
        return info

    def run(self):
        root = self.s["root"]
        if not root or not os.path.isdir(root):
            raise RuntimeError(tr("no_folder", root=root))
        t0 = time.time()
        self.db.ensure(self.s.get("db_max_age_days", 7))
        try:
            self.roms = RomsLab(self.log, self.progress)
            self.roms.ensure(self.s.get("db_max_age_days", 7), force=bool(self.s.get("_refresh_roms")))
        except Exception as e:
            self.log(tr("rl_fail", e=e))
            self.roms = None
        self.log(tr("scanning", root=root))
        files = list_files(root)
        cache = self._load(self.cache_path)
        self._used = set()
        state = self._load(self.state_path)
        known = set(state.get("known", []))
        first_run = not known

        games = {}
        unknown, problems = [], []

        def game(bt):
            if bt not in games:
                games[bt] = {"base": [], "upd": [], "dlc": {}}
            return games[bt]

        for i, (p, size, mtime, ctime) in enumerate(files):
            rel = os.path.relpath(p, root)
            if self.progress:
                self.progress("scan", i + 1, len(files))
            info = self.identify(p, rel, size, mtime, cache)
            fn = os.path.basename(p)
            hint = folder_hint(rel)
            if not info["tid"]:
                # ταίριασμα από όνομα (π.χ. XCI χωρίς ID)
                kind = name_hint(fn) or hint or "base"
                text = clean_filename(fn)
                if kind == "dlc":
                    parent = os.path.basename(os.path.dirname(p))
                    bt = self.db.match_name(clean_filename(parent)) or self.db.match_name(text)
                else:
                    bt = self.db.match_name(text)
                if not bt:
                    unknown.append({"path": rel, "size": size, "added": ctime})
                    continue
                info.update(src="name", kind=kind)
                info["tid"] = bt if kind == "base" else ("%016X" % (int(bt, 16) | 0x800) if kind == "upd" else None)
                if info["ver"] is None:
                    info["ver"] = 0 if kind != "upd" else None
            else:
                bt = base_of(info["tid"])
            kind = info["kind"]
            f = {"path": rel, "size": size, "ver": info["ver"], "src": info["src"], "fmt": os.path.splitext(fn)[1][1:].upper(),
                 "added": ctime, "tid": info["tid"]}
            g = game(bt)
            if kind == "base":
                g["base"].append(f)
            elif kind == "upd":
                g["upd"].append(f)
            else:
                g["dlc"].setdefault(info["tid"] or ("?" + fn), []).append(f)
            if hint and hint != kind:
                lbl = {"base": "BASE", "upd": "UPDATE", "dlc": "DLC"}
                problems.append({"kind": "misplaced", "game": bt, "path": rel, "code": "misplaced", "args": [kind, hint],
                                 "msg": tr("m_misplaced", a=lbl[kind], b=lbl[hint])})

        self._save(self.cache_path, {k: v for k, v in cache.items() if k in self._used})

        # ---- κατασκευή εγγραφών
        out_games = []
        new_files = [] if first_run else [p for p, *_ in files if os.path.relpath(p, root) not in known]
        new_rel = set(os.path.relpath(p, root) for p in new_files)
        for bt, g in games.items():
            meta = self.db.titles.get(bt, {})
            if meta.get("name"):
                name = display_name(meta["name"])
            else:
                src = (g["base"] or g["upd"] or [x for v in g["dlc"].values() for x in v])[0]
                name = clean_filename(src["path"]) or bt
            # update
            upd_ver = max([f["ver"] or 0 for f in g["upd"]], default=0) or None
            latest, latest_date = self.db.latest_version(bt)
            upd = {"have": bool(g["upd"]), "ver": upd_ver, "num": vnum(upd_ver) if upd_ver else None,
                   "date": self.db.version_date(bt, upd_ver) if upd_ver else None,
                   "latest": latest, "latestNum": vnum(latest) if latest else None, "latestDate": latest_date,
                   "outdated": bool(latest and upd_ver and upd_ver < latest),
                   "files": sorted(g["upd"], key=lambda f: -(f["ver"] or 0))}
            # dlc
            all_dlc = sorted(set(self.db.dlc_by_base.get(bt, [])) | set(k for k in g["dlc"] if not k.startswith("?")))
            items = []
            for d in all_dlc:
                dm = self.db.titles.get(d, {})
                items.append({"id": d, "name": strip_tm(dm.get("name")) or (clean_filename(g["dlc"][d][0]["path"]) if d in g["dlc"] else d),
                              "have": d in g["dlc"], "files": g["dlc"].get(d, [])})
            for k, fl in g["dlc"].items():
                if k.startswith("?"):
                    items.append({"id": None, "name": clean_filename(fl[0]["path"]), "have": True, "files": fl})
            items.sort(key=lambda x: (not x["have"], x["name"].lower()))
            n_have = sum(1 for x in items if x["have"])
            all_files = g["base"] + g["upd"] + [x for v in g["dlc"].values() for x in v]
            flags = []
            if not g["base"]:
                flags.append(tr("flag_nobase"))
                problems.append({"kind": "nobase", "game": bt, "path": all_files[0]["path"], "code": "nobase", "args": [],
                                 "msg": tr("m_nobase")})
            # διπλά
            seen = {}
            for f in all_files:
                k2 = (f["tid"], f["ver"])
                seen.setdefault(k2, []).append(f)
            for (tid, ver), fl in seen.items():
                if len(fl) > 1 and tid:
                    for f in fl[1:]:
                        same = f["size"] == fl[0]["size"]
                        code = "dup_same" if same else "dup_diff"
                        problems.append({"kind": "duplicate", "game": bt, "path": f["path"], "code": code,
                                         "args": [fl[0]["path"]], "msg": tr("m_" + code, a=fl[0]["path"])})
            # παλιά updates
            if len(g["upd"]) > 1:
                for f in g["upd"]:
                    if (f["ver"] or 0) < (upd_ver or 0):
                        problems.append({"kind": "oldupd", "game": bt, "path": f["path"], "code": "oldupd",
                                         "args": [vnum(f["ver"]), vnum(upd_ver)],
                                         "msg": tr("m_oldupd", a=vnum(f["ver"]), b=vnum(upd_ver))})
            out_games.append({
                "id": bt, "name": name, "publisher": meta.get("publisher"), "developer": meta.get("developer"),
                "release": meta.get("releaseDate"), "cats": meta.get("category") or [], "players": meta.get("numberOfPlayers"),
                "desc": meta.get("description"), "intro": meta.get("intro"), "langs": meta.get("languages") or [],
                "iconRemote": meta.get("iconUrl"), "banner": meta.get("bannerUrl"), "shots": meta.get("screenshots") or [],
                "icon": None, "known": bool(meta),
                "added": min(f["added"] for f in all_files), "size": sum(f["size"] for f in all_files),
                "isNew": any(f["path"] in new_rel for f in all_files),
                "base": {"have": bool(g["base"]), "files": g["base"]},
                "upd": upd, "dlc": {"have": n_have, "total": len(items), "items": items},
                "flags": flags, "roms": self.roms.match(name) if self.roms else None,
            })
        for u in unknown:
            problems.append({"kind": "unknown", "game": None, "path": u["path"], "code": "unknown", "args": [],
                             "msg": tr("m_unknown")})
        out_games.sort(key=lambda g: g["name"].lower())
        for g in out_games:
            g["problems"] = sum(1 for p in problems if p["game"] == g["id"])

        state["known"] = [os.path.relpath(p, root) for p, *_ in files]
        self._save(self.state_path, state)

        new_games = [g["name"] for g in out_games if g["isNew"]]
        stats = {
            "games": len(out_games), "files": len(files),
            "withUpd": sum(1 for g in out_games if g["upd"]["have"]),
            "outdated": sum(1 for g in out_games if g["upd"]["outdated"]),
            "withDlc": sum(1 for g in out_games if g["dlc"]["have"]),
            "dlcFiles": sum(g["dlc"]["have"] for g in out_games),
            "problems": len(problems), "unknown": len(unknown),
            "size": sum(g["size"] for g in out_games) + sum(u["size"] for u in unknown),
        }
        result = {"app": APP_NAME, "version": APP_VERSION, "credit": APP_CREDIT, "team": APP_TEAM, "lang": LANG,
                  "generated": int(time.time()), "root": root, "stats": stats,
                  "games": out_games, "problems": problems, "unknown": unknown, "newFiles": sorted(new_rel)}
        self.write_site(result)
        self.log(tr("done", t=time.time() - t0, g=stats["games"], u=stats["withUpd"], d=stats["withDlc"], p=stats["problems"]))
        return result, new_games

    # ---- εξαγωγή site
    def write_site(self, result):
        out = out_dir_for(self.s)
        img = os.path.join(out, "img")
        os.makedirs(img, exist_ok=True)
        need = [g for g in result["games"] if g["iconRemote"]]
        for i, g in enumerate(need):
            fp = os.path.join(img, g["id"] + ".jpg")
            if not os.path.exists(fp):
                if self.progress:
                    self.progress("covers", i + 1, len(need))
                try:
                    data = http_get(g["iconRemote"])
                    with open(fp + ".tmp", "wb") as f:
                        f.write(data)
                    os.replace(fp + ".tmp", fp)
                except Exception:
                    pass
            if os.path.exists(fp):
                g["icon"] = "img/" + g["id"] + ".jpg"
        js = "window.SWITCH_DATA = " + json.dumps(result, ensure_ascii=False, separators=(",", ":")) + ";"
        with open(os.path.join(out, "data.js"), "w", encoding="utf-8") as f:
            f.write(js)
        with open(os.path.join(out, "data.json"), "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, separators=(",", ":"))
        with open(os.path.join(out, "index.html"), "w", encoding="utf-8") as f:
            f.write(HTML_TEMPLATE.replace("{{APP}}", APP_NAME).replace("{{VER}}", APP_VERSION)
                    .replace("{{CREDIT}}", APP_CREDIT).replace("{{TEAM}}", APP_TEAM))
        self.log(tr("catalog_at", p=os.path.join(out, "index.html")))
        self.write_romslab(result)
        if self.s.get("sync_auto", True) and (self.s.get("sync_dir") or "").strip():
            try:
                sync_library(self.s, result, self.log, out)
            except Exception as e:
                self.log(tr("sync_fail", e=e))

    def write_romslab(self, result):
        """Ξεχωριστή σελίδα με τον κατάλογο της RomSlab (δεν αλλάζει τα παιχνίδια του χρήστη)."""
        try:
            roms = getattr(self, "roms", None)
            if roms is None or not getattr(roms, "items", None):
                r = RomsLab(self.log, self.progress)
                r.load()
                roms = r
            if not roms or not roms.items:
                return
            data = build_romslab_data(self.db, roms, result.get("games"))
            out = out_dir_for(self.s)
            with open(os.path.join(out, "romslab-data.js"), "w", encoding="utf-8") as f:
                f.write("window.ROMSLAB_DATA = " + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + ";")
            with open(os.path.join(out, "romslab.html"), "w", encoding="utf-8") as f:
                f.write(ROMSLAB_TEMPLATE.replace("{{APP}}", APP_NAME).replace("{{VER}}", APP_VERSION)
                        .replace("{{CREDIT}}", APP_CREDIT).replace("{{TEAM}}", APP_TEAM))
            self.log(tr("rl_page_ok", p=os.path.join(out, "romslab.html"), n=data["stats"]["total"]))
        except Exception as e:
            self.log(tr("rl_page_fail", e=e))


# --------------------------------------------------------------------------------------
# 5b. Αυτόματη λήψη από RomSlab / DataNodes (με πραγματικό browser) + τοπική γέφυρα για τον κατάλογο
# --------------------------------------------------------------------------------------
BRIDGE_PORTS = list(range(48765, 48776))


def _find_browser():
    cands = []
    if os.name == "nt":
        for base in (os.environ.get("PROGRAMFILES", r"C:\Program Files"),
                     os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)"),
                     os.environ.get("LOCALAPPDATA", "")):
            if not base:
                continue
            cands += [os.path.join(base, r"Google\Chrome\Application\chrome.exe"),
                      os.path.join(base, r"Microsoft\Edge\Application\msedge.exe")]
    for name in ("google-chrome", "chromium", "chromium-browser", "microsoft-edge", "msedge"):
        p = shutil.which(name)
        if p:
            cands.append(p)
    for c in cands:
        if os.path.isfile(c):
            return c
    return None


def _ensure_selenium(log):
    try:
        import selenium  # noqa: F401
        return True
    except ImportError:
        pass
    log(tr("dl_selenium"))
    py = sys.executable
    if py.lower().endswith("pythonw.exe"):
        alt = py[:-len("pythonw.exe")] + "python.exe"
        if os.path.exists(alt):
            py = alt
    flags = 0x08000000 if os.name == "nt" else 0
    for extra in ([], ["--user"]):
        try:
            subprocess.call([py, "-m", "pip", "install", "--disable-pip-version-check", *extra, "selenium"],
                            creationflags=flags)
        except Exception:
            pass
        try:
            sp = site.getusersitepackages()
            if sp not in sys.path:
                sys.path.append(sp)
            importlib.invalidate_caches()
            import selenium  # noqa: F401
            return True
        except ImportError:
            continue
    return False


class DownloadManager:
    """Ουρά λήψεων: απευθείας HTTP για απλούς συνδέσμους, πραγματικός browser (CDP/Selenium) για DataNodes."""

    def __init__(self, log=None, notify=None):
        self.log = log or (lambda m: None)
        self.notify = notify or (lambda title, msg: None)
        self.dir = os.path.join(os.path.expanduser("~"), "Downloads", APP_NAME)
        self.rl = RomsLab()
        self.jobs, self.seq = {}, 0
        self.lock = threading.Lock()
        self.browser_lock = threading.Lock()
        self.click_timeout = 45
        self.check_timeout = 300

    def snapshot(self):
        with self.lock:
            return [dict(j) for j in sorted(self.jobs.values(), key=lambda x: x["id"])]

    def _set(self, jid, **kw):
        with self.lock:
            self.jobs[jid].update(kw)

    def start(self, url, label="", game=""):
        with self.lock:
            self.seq += 1
            jid = self.seq
            self.jobs[jid] = {"id": jid, "url": url, "label": label, "game": game, "state": "queued",
                              "got": 0, "total": 0, "file": None, "error": None, "started": int(time.time())}
        threading.Thread(target=self._run, args=(jid, url), daemon=True).start()
        return jid

    def _run(self, jid, url):
        self._set(jid, state="opening")
        try:
            host = urllib.parse.urlparse(url).netloc.lower().replace("www.", "")
            if host == "datanodes.to":
                self._datanodes(jid, url)
            else:
                self._direct(jid, url)
        except Exception as e:
            self._set(jid, state="error", error=str(e))
            self.log(tr("dl_fail", e=e))

    def _direct(self, jid, url):
        os.makedirs(self.dir, exist_ok=True)
        req = urllib.request.Request(url, headers={"User-Agent": ROMSLAB_UA, "Accept": "*/*"})
        with urllib.request.urlopen(req, timeout=60) as r:
            ctype = (r.headers.get("Content-Type") or "").lower()
            if "text/html" in ctype:
                webbrowser.open(url)
                self._set(jid, state="manual")
                self.log(tr("dl_manual", url=url))
                return
            cd = r.headers.get("Content-Disposition") or ""
            m = re.search(r"filename\*?=(?:UTF-8'')?\"?([^\";]+)", cd, re.I)
            name = urllib.parse.unquote(m.group(1)) if m else ""
            if not name:
                name = urllib.parse.unquote(os.path.basename(urllib.parse.urlparse(url).path)) or "download.bin"
            name = re.sub(r'[<>:"/\\|?*]', "_", name)
            path = os.path.join(self.dir, name)
            base, ext = os.path.splitext(path)
            n = 2
            while os.path.exists(path):
                path = f"{base} ({n}){ext}"
                n += 1
            total = int(r.headers.get("Content-Length") or 0)
            self._set(jid, state="downloading", file=os.path.basename(path), total=total)
            got = 0
            with open(path + ".part", "wb") as f:
                while True:
                    chunk = r.read(1 << 16)
                    if not chunk:
                        break
                    f.write(chunk)
                    got += len(chunk)
                    self._set(jid, got=got)
            os.replace(path + ".part", path)
            self._set(jid, state="done", got=got)
            self.log(tr("dl_done", name=os.path.basename(path)))
            self.notify(APP_NAME, tr("dl_done", name=os.path.basename(path)))

    @staticmethod
    def _close_extra_tabs(drv):
        try:
            hs = drv.window_handles
            if len(hs) <= 1:
                return
            main = hs[0]
            for h in hs:
                drv.switch_to.window(h)
                if "datanodes.to" in (drv.current_url or ""):
                    main = h
            for h in hs:
                if h != main:
                    drv.switch_to.window(h)
                    drv.close()
            drv.switch_to.window(main)
        except Exception:
            pass

    def _datanodes(self, jid, url):
        os.makedirs(self.dir, exist_ok=True)
        exe = _find_browser()
        if not exe:
            webbrowser.open(url)
            self._set(jid, state="manual")
            self.log(tr("dl_manual", url=url))
            return
        if not _ensure_selenium(self.log):
            webbrowser.open(url)
            self._set(jid, state="manual")
            self.log(tr("dl_manual", url=url))
            return
        from selenium import webdriver
        edge = "msedge" in os.path.basename(exe).lower()
        if edge:
            from selenium.webdriver.edge.options import Options as BrowserOptions
            from selenium.webdriver.edge.service import Service as BrowserService
        else:
            from selenium.webdriver.chrome.options import Options as BrowserOptions
            from selenium.webdriver.chrome.service import Service as BrowserService
        with self.browser_lock:
            prof = os.path.join(data_dir(), "browser_profile")
            os.makedirs(prof, exist_ok=True)
            s = socket.socket()
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
            s.close()
            args = [exe, f"--remote-debugging-port={port}", f"--user-data-dir={prof}", "--no-first-run",
                    "--no-default-browser-check", "--window-size=1140,860", "--window-position=80,60", "about:blank"]
            proc = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            drv = None
            try:
                for _ in range(80):
                    time.sleep(0.25)
                    try:
                        socket.create_connection(("127.0.0.1", port), 0.3).close()
                        break
                    except OSError:
                        pass
                o = BrowserOptions()
                o.add_experimental_option("debuggerAddress", f"127.0.0.1:{port}")
                drv = (webdriver.Edge(options=o, service=BrowserService()) if edge
                       else webdriver.Chrome(options=o, service=BrowserService()))
                try:
                    drv.execute_cdp_cmd("Browser.setDownloadBehavior",
                                        {"behavior": "allow", "downloadPath": self.dir, "eventsEnabled": False})
                except Exception:
                    try:
                        drv.execute_cdp_cmd("Page.setDownloadBehavior", {"behavior": "allow", "downloadPath": self.dir})
                    except Exception:
                        pass
                before = set(os.listdir(self.dir))
                drv.execute_script("window.location.href = arguments[0];", url)
                self.log(tr("dl_browser"))
                ok = False
                deadline = time.time() + self.click_timeout
                while time.time() < deadline:
                    time.sleep(0.7)
                    try:
                        st = drv.execute_script(
                            "const b=document.getElementById('method_free');"
                            "return b ? (!b.disabled && b.offsetParent !== null) : false;")
                    except Exception:
                        continue
                    if st:
                        ok = True
                        break
                if not ok:
                    raise RuntimeError(tr("dl_err_continue"))
                self._set(jid, state="checking")
                drv.execute_script("document.getElementById('method_free').click();")
                clicked = False
                deadline = time.time() + self.check_timeout
                while time.time() < deadline:
                    time.sleep(1.0)
                    self._close_extra_tabs(drv)
                    try:
                        r = drv.execute_script("""
                          for (const l of document.querySelectorAll('.dl-lane')) {
                            if (l.classList.contains('dl-lane-prem')) continue;
                            const b = l.querySelector('.dl-lane-act .btn');
                            if (b && !b.classList.contains('dl-lane-locked') && !/unlock/i.test(b.textContent)) return 'ok';
                          }
                          return '';""")
                    except Exception:
                        continue
                    if r == "ok":
                        clicked = True
                        break
                if not clicked:
                    raise RuntimeError(tr("dl_err_check"))
                self._set(jid, state="starting")
                drv.execute_script("""
                  for (const l of document.querySelectorAll('.dl-lane')) {
                    if (l.classList.contains('dl-lane-prem')) continue;
                    const b = l.querySelector('.dl-lane-act .btn');
                    if (b && !b.classList.contains('dl-lane-locked') && !/unlock/i.test(b.textContent)) { b.click(); break; }
                  }""")
                deadline = time.time() + 1200
                last_size, last_change, final = -1, time.time(), None
                while time.time() < deadline:
                    time.sleep(1.5)
                    try:
                        names = [n for n in os.listdir(self.dir) if n not in before and not n.lower().startswith("downloads.htm")]
                    except OSError:
                        continue
                    real = [n for n in names if not n.lower().endswith((".htm", ".html", ".crdownload"))]
                    part = [n for n in names if n.lower().endswith(".crdownload")]
                    if part:
                        try:
                            self._set(jid, state="downloading", got=sum(os.path.getsize(os.path.join(self.dir, n)) for n in part),
                                      file=part[0][:-len(".crdownload")])
                        except OSError:
                            pass
                        last_change = time.time()
                    elif real:
                        try:
                            sz = sum(os.path.getsize(os.path.join(self.dir, n)) for n in real)
                        except OSError:
                            sz = 0
                        if sz != last_size:
                            last_size, last_change = sz, time.time()
                            self._set(jid, state="downloading", got=sz, file=real[0])
                        elif time.time() - last_change > 3:
                            final = real[0]
                            break
                if not final:
                    raise RuntimeError(tr("dl_err_file"))
                self._set(jid, state="done", file=final, got=os.path.getsize(os.path.join(self.dir, final)))
                self.log(tr("dl_done", name=final))
                self.notify(APP_NAME, tr("dl_done", name=final))
            except Exception as e:
                self._set(jid, state="error", error=str(e))
                self.log(tr("dl_fail", e=e))
            finally:
                try:
                    if drv:
                        drv.quit()
                except Exception:
                    pass
                try:
                    proc.terminate()
                except Exception:
                    pass
                time.sleep(0.5)
                try:
                    if proc.poll() is None:
                        proc.kill()
                except Exception:
                    pass
                try:  # καθάρισμα διαφημιστικών λήψεων (.htm) που άνοιξαν popup tabs
                    for n in os.listdir(self.dir):
                        if n.lower().startswith("downloads.htm"):
                            os.remove(os.path.join(self.dir, n))
                except Exception:
                    pass


class BridgeServer(threading.Thread):
    """Μικρός τοπικός διακομιστής (127.0.0.1) που επιτρέπει στον HTML κατάλογο να ζητά λήψεις από την εφαρμογή."""

    def __init__(self, manager):
        super().__init__(daemon=True)
        self.manager = manager
        self.port = None
        self.httpd = None

    def run(self):
        for port in BRIDGE_PORTS:
            try:
                httpd = ThreadingHTTPServer(("127.0.0.1", port), self._handler())
            except OSError:
                continue
            httpd.daemon_threads = True
            self.httpd, self.port = httpd, port
            try:
                httpd.serve_forever()
            except Exception:
                pass
            return

    def stop(self):
        try:
            if self.httpd:
                self.httpd.shutdown()
                self.httpd.server_close()
        except Exception:
            pass

    def _handler(self):
        mgr = self.manager

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _cors(self):
                self.send_header("Access-Control-Allow-Origin", "*")
                self.send_header("Access-Control-Allow-Headers", "Content-Type")
                self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
                # επιτρέπει σε https σελίδα (GitHub Pages) να μιλάει με το τοπικό bridge
                self.send_header("Access-Control-Allow-Private-Network", "true")

            def _json(self, obj, code=200):
                body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
                self.send_response(code)
                self._cors()
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)

            def do_OPTIONS(self):
                self.send_response(204)
                self._cors()
                self.end_headers()

            def do_GET(self):
                u = urllib.parse.urlparse(self.path)
                qs = urllib.parse.parse_qs(u.query)
                if u.path == "/ping":
                    return self._json({"ok": True, "app": APP_NAME, "version": APP_VERSION})
                if u.path == "/jobs":
                    return self._json({"jobs": mgr.snapshot()})
                if u.path == "/links":
                    page = (qs.get("url") or [""])[0]
                    if not page.startswith(ROMSLAB + "/"):
                        return self._json({"error": "bad url", "links": []}, 400)
                    try:
                        return self._json({"links": mgr.rl.links(page)})
                    except Exception as e:
                        return self._json({"error": str(e), "links": []}, 502)
                return self._json({"error": "not found"}, 404)

            def do_POST(self):
                u = urllib.parse.urlparse(self.path)
                if u.path != "/download":
                    return self._json({"error": "not found"}, 404)
                try:
                    n = int(self.headers.get("Content-Length") or 0)
                    data = json.loads(self.rfile.read(n) or b"{}")
                except Exception:
                    return self._json({"error": "bad json"}, 400)
                url = str(data.get("url") or "")
                pu = urllib.parse.urlparse(url)
                if pu.scheme not in ("http", "https") or not pu.netloc or pu.hostname in ("localhost", "127.0.0.1"):
                    return self._json({"error": "bad url"}, 400)
                jid = mgr.start(url, str(data.get("label") or ""), str(data.get("game") or ""))
                return self._json({"id": jid})

        return H


HTML_TEMPLATE = r"""@@HTML@@"""


ROMSLAB_TEMPLATE = r"""@@ROMSLAB_HTML@@"""


# --------------------------------------------------------------------------------------
# 6. Γραφικό περιβάλλον (PyQt6)
# --------------------------------------------------------------------------------------
def run_gui(start_in_tray=False):
    ensure_dependencies()
    set_lang(load_settings().get("lang") or "")
    from PyQt6 import QtCore, QtGui, QtWidgets
    from PyQt6.QtCore import Qt

    class Worker(QtCore.QThread):
        log = QtCore.pyqtSignal(str)
        prog = QtCore.pyqtSignal(str, int, int)
        done = QtCore.pyqtSignal(object, object)

        def __init__(self, fn):
            super().__init__()
            self.fn = fn

        def run(self):
            try:
                r = self.fn(self.log.emit, lambda l, a, b: self.prog.emit(l, a, b))
                self.done.emit(r, None)
            except Exception as e:
                self.done.emit(None, e)

    STYLE = """
    QWidget { background:#0f1218; color:#e8ebf2; font-family:'Segoe UI'; font-size:10.5pt; }
    QLabel, QCheckBox { background:transparent; }
    QLabel#title { font-size:20pt; font-weight:700; }
    QLabel#sub { color:#8b93a7; }
    QFrame#card { background:#171b24; border:1px solid #232a37; border-radius:14px; }
    QLabel#statnum { font-size:20pt; font-weight:700; color:#fff; }
    QLabel#statlbl { color:#8b93a7; font-size:9pt; }
    QLabel#step { color:#c9cfdb; }
    QPushButton { background:#232a37; border:1px solid #2e3747; border-radius:10px; padding:9px 16px; }
    QPushButton:hover { background:#2c3445; }
    QPushButton#primary { background:#e60012; border:none; color:white; font-weight:700; font-size:11.5pt; padding:12px 22px; }
    QPushButton#primary:hover { background:#ff1f30; }
    QPushButton#primary:disabled { background:#5a2328; color:#bbb; }
    QPushButton#blue { background:#00a5c4; border:none; color:white; font-weight:700; }
    QPushButton#blue:hover { background:#00c3e3; }
    QComboBox { background:#171b24; border:1px solid #2e3747; border-radius:8px; padding:6px 10px; }
    QLineEdit, QSpinBox { background:#0b0d12; border:1px solid #2e3747; border-radius:8px; padding:7px; }
    QPlainTextEdit { background:#0b0d12; border:1px solid #232a37; border-radius:10px; font-family:Consolas; font-size:9.5pt; }
    QProgressBar { background:#0b0d12; border:1px solid #232a37; border-radius:6px; height:10px; text-align:center; font-size:8pt; }
    QProgressBar::chunk { background:qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #00c3e3, stop:1 #e60012); border-radius:6px; }
    QCheckBox::indicator { width:18px; height:18px; }
    """

    def make_icon():
        pm = QtGui.QPixmap(64, 64)
        pm.fill(Qt.GlobalColor.transparent)
        p = QtGui.QPainter(pm)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QtGui.QColor("#00c3e3"))
        p.drawRoundedRect(4, 6, 26, 52, 12, 12)
        p.setBrush(QtGui.QColor("#e60012"))
        p.drawRoundedRect(34, 6, 26, 52, 12, 12)
        p.setBrush(QtGui.QColor("#ffffff"))
        p.drawEllipse(12, 16, 10, 10)
        p.drawEllipse(42, 38, 10, 10)
        p.end()
        return QtGui.QIcon(pm)

    class Main(QtWidgets.QWidget):
        sig_ready = QtCore.pyqtSignal(object)
        sig_log = QtCore.pyqtSignal(str)
        sig_note = QtCore.pyqtSignal(str)

        def __init__(self):
            super().__init__()
            self.sig_ready.connect(self.on_sig)
            self.s = load_settings()
            self.worker = None
            self.last_sig = None
            self.pending_sig = None
            self.db = TitleDB()
            self.setWindowTitle(f"{APP_NAME} v{APP_VERSION} – {tr('win_title')}")
            self.setWindowIcon(make_icon())
            self.resize(900, 760)
            self.setStyleSheet(STYLE)
            self.build()
            self.tray = QtWidgets.QSystemTrayIcon(make_icon(), self)
            self.tray_menu()
            self.tray.setToolTip(APP_NAME)
            self.tray.activated.connect(lambda r: self.show_normal() if r == QtWidgets.QSystemTrayIcon.ActivationReason.Trigger else None)
            self.tray.show()
            self.dl = DownloadManager(log=self.sig_log.emit, notify=lambda t, m: self.sig_note.emit(m))
            self.sig_log.connect(self.log)
            self.sig_note.connect(self._notify)
            self.bridge = BridgeServer(self.dl)
            self.bridge.start()
            self.timer = QtCore.QTimer(self)
            self.timer.timeout.connect(self.watch_tick)
            self.apply_watch()
            self.load_last_stats()
            QtCore.QTimer.singleShot(800, self.scan)

        def tray_menu(self):
            m = QtWidgets.QMenu(self)
            m.addAction(tr("t_open"), self.show_normal)
            m.addAction(tr("scan_now").replace("  ", " "), self.scan)
            m.addAction(tr("open_cat").replace("  ", " "), self.open_site)
            m.addAction(tr("open_rl").replace("  ", " "), self.open_romslab)
            m.addSeparator()
            m.addAction(tr("t_exit"), self.quit_app)
            self.tray.setContextMenu(m)
            self._tray_menu = m

        def change_lang(self, idx):
            code = ["el", "en"][idx]
            if code == LANG:
                return
            self.s["lang"] = code
            save_settings(self.s)
            set_lang(code)
            logtxt = self.logw.toPlainText()
            busy = self.busy()
            old = self.layout()
            QtWidgets.QWidget().setLayout(old)      # αφαιρεί το παλιό layout / drops old layout
            self.build()
            self.logw.setPlainText(logtxt)
            self.scan_btn.setEnabled(not busy)
            self.setWindowTitle(f"{APP_NAME} v{APP_VERSION} – {tr('win_title')}")
            self.tray_menu()
            self.load_last_stats()
            self.log(tr("lang_changed"))

        # ---------- UI
        def build(self):
            L = QtWidgets.QVBoxLayout(self)
            L.setContentsMargins(22, 18, 22, 14)
            L.setSpacing(12)
            hdr = QtWidgets.QHBoxLayout()
            ic = QtWidgets.QLabel()
            ic.setPixmap(make_icon().pixmap(48, 48))
            hdr.addWidget(ic)
            tv = QtWidgets.QVBoxLayout()
            t = QtWidgets.QLabel(APP_NAME)
            t.setObjectName("title")
            st = QtWidgets.QLabel(tr("subtitle"))
            st.setObjectName("sub")
            tv.addWidget(t)
            tv.addWidget(st)
            hdr.addLayout(tv)
            hdr.addStretch()
            self.lang_cb = QtWidgets.QComboBox()
            self.lang_cb.addItems(["ΕΛ  Ελληνικά", "EN  English"])
            self.lang_cb.setCurrentIndex(0 if LANG == "el" else 1)
            self.lang_cb.currentIndexChanged.connect(self.change_lang)
            hdr.addWidget(self.lang_cb)
            ver = QtWidgets.QLabel(f"  v{APP_VERSION}")
            ver.setObjectName("sub")
            hdr.addWidget(ver)
            L.addLayout(hdr)

            # βήματα
            steps = QtWidgets.QFrame()
            steps.setObjectName("card")
            sv = QtWidgets.QVBoxLayout(steps)
            sv.setContentsMargins(16, 12, 16, 12)
            for s in [tr("step1"), tr("step2"), tr("step3")]:
                l = QtWidgets.QLabel(s)
                l.setObjectName("step")
                sv.addWidget(l)
            L.addWidget(steps)

            # φάκελος
            fc = QtWidgets.QFrame()
            fc.setObjectName("card")
            g = QtWidgets.QGridLayout(fc)
            g.setContentsMargins(16, 14, 16, 14)
            g.addWidget(QtWidgets.QLabel(tr("folder")), 0, 0)
            self.root_ed = QtWidgets.QLineEdit(self.s["root"])
            self.root_ed.editingFinished.connect(self.root_changed)
            g.addWidget(self.root_ed, 0, 1)
            b = QtWidgets.QPushButton(tr("change"))
            b.clicked.connect(self.pick_root)
            g.addWidget(b, 0, 2)
            g.addWidget(QtWidgets.QLabel(tr("written_to")), 1, 0)
            self.out_lbl = QtWidgets.QLabel()
            self.out_lbl.setObjectName("sub")
            self.out_lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            g.addWidget(self.out_lbl, 1, 1, 1, 2)
            self.update_out_lbl()
            L.addWidget(fc)

            # κουμπιά
            bl = QtWidgets.QHBoxLayout()
            self.scan_btn = QtWidgets.QPushButton(tr("scan_now"))
            self.scan_btn.setObjectName("primary")
            self.scan_btn.clicked.connect(self.scan)
            bl.addWidget(self.scan_btn)
            ob = QtWidgets.QPushButton(tr("open_cat"))
            ob.setObjectName("blue")
            ob.clicked.connect(self.open_site)
            bl.addWidget(ob)
            rlb = QtWidgets.QPushButton(tr("open_rl"))
            rlb.clicked.connect(self.open_romslab)
            bl.addWidget(rlb)
            db = QtWidgets.QPushButton(tr("upd_db"))
            db.clicked.connect(self.update_db)
            bl.addWidget(db)
            pdf = QtWidgets.QPushButton("📄  PDF")
            pdf.setToolTip(tr("pdf_tip"))
            pdf.clicked.connect(self.open_pdf)
            bl.addWidget(pdf)
            fo = QtWidgets.QPushButton("📂")
            fo.setToolTip(tr("open_folder"))
            fo.clicked.connect(lambda: QtGui.QDesktopServices.openUrl(QtCore.QUrl.fromLocalFile(out_dir_for(self.s))))
            bl.addWidget(fo)
            L.addLayout(bl)

            # στατιστικά
            sc = QtWidgets.QHBoxLayout()
            self.stat = {}
            for key, lbl in [("games", tr("s_games")), ("withUpd", tr("s_upd")), ("outdated", tr("s_old")),
                             ("withDlc", tr("s_dlc")), ("problems", tr("s_prob")), ("size", tr("s_size"))]:
                f = QtWidgets.QFrame()
                f.setObjectName("card")
                v = QtWidgets.QVBoxLayout(f)
                v.setContentsMargins(12, 10, 12, 10)
                n = QtWidgets.QLabel("–")
                n.setObjectName("statnum")
                l = QtWidgets.QLabel(lbl)
                l.setObjectName("statlbl")
                v.addWidget(n)
                v.addWidget(l)
                self.stat[key] = n
                sc.addWidget(f)
            L.addLayout(sc)

            # επιλογές
            oc = QtWidgets.QFrame()
            oc.setObjectName("card")
            og = QtWidgets.QGridLayout(oc)
            og.setContentsMargins(16, 12, 16, 12)
            self.cb_watch = QtWidgets.QCheckBox(tr("watch"))
            self.cb_watch.setChecked(self.s["auto_watch"])
            self.cb_watch.toggled.connect(self.opts_changed)
            og.addWidget(self.cb_watch, 0, 0)
            self.sp_int = QtWidgets.QSpinBox()
            self.sp_int.setRange(15, 3600)
            self.sp_int.setSuffix(tr("sec"))
            self.sp_int.setValue(int(self.s["interval"]))
            self.sp_int.valueChanged.connect(self.opts_changed)
            og.addWidget(self.sp_int, 0, 1)
            self.cb_start = QtWidgets.QCheckBox(tr("autostart"))
            self.cb_start.setChecked(self.s["start_with_windows"])
            self.cb_start.toggled.connect(self.opts_changed)
            og.addWidget(self.cb_start, 1, 0, 1, 2)
            self.cb_tray = QtWidgets.QCheckBox(tr("to_tray"))
            self.cb_tray.setChecked(self.s["minimize_to_tray"])
            self.cb_tray.toggled.connect(self.opts_changed)
            og.addWidget(self.cb_tray, 2, 0, 1, 2)
            og.setColumnStretch(2, 1)
            L.addWidget(oc)

            self.pb = QtWidgets.QProgressBar()
            self.pb.setRange(0, 100)
            self.pb.setValue(0)
            self.pb_lbl = QtWidgets.QLabel(tr("ready"))
            self.pb_lbl.setObjectName("sub")
            L.addWidget(self.pb_lbl)
            L.addWidget(self.pb)
            self.logw = QtWidgets.QPlainTextEdit()
            self.logw.setReadOnly(True)
            L.addWidget(self.logw, 1)
            ft = QtWidgets.QLabel(f"{APP_NAME} v{APP_VERSION} · Developer: {APP_CREDIT} · {APP_TEAM} · "
                                  f"{tr('data')}: titledb (blawar)")
            ft.setObjectName("sub")
            ft.setAlignment(Qt.AlignmentFlag.AlignCenter)
            L.addWidget(ft)

        # ---------- helpers
        def log(self, msg):
            self.logw.appendPlainText(time.strftime("[%H:%M:%S] ") + msg)

        def prog(self, label, a, b):
            names = {"scan": tr("p_scan"), "covers": tr("p_covers")}
            self.pb.setRange(0, 100 if b else 0)
            if b:
                self.pb.setValue(int(a * 100 / b))
                if label in names:
                    self.pb_lbl.setText(f"{names[label]}: {a}/{b}")
                else:
                    self.pb_lbl.setText(f"{tr('p_dl')} {label}: {a / 1048576:.0f} / {b / 1048576:.0f} MB")
            else:
                self.pb_lbl.setText(f"{tr('p_dl')} {label}: {a / 1048576:.0f} MB")

        def update_out_lbl(self):
            self.out_lbl.setText(os.path.join(out_dir_for(self.s), "index.html"))

        def pick_root(self):
            d = QtWidgets.QFileDialog.getExistingDirectory(self, tr("folder").strip("📁 :"), self.s["root"])
            if d:
                self.root_ed.setText(os.path.normpath(d))
                self.root_changed()

        def root_changed(self):
            self.s["root"] = self.root_ed.text().strip()
            save_settings(self.s)
            self.update_out_lbl()
            self.last_sig = None

        def opts_changed(self):
            self.s["auto_watch"] = self.cb_watch.isChecked()
            self.s["interval"] = self.sp_int.value()
            self.s["minimize_to_tray"] = self.cb_tray.isChecked()
            want = self.cb_start.isChecked()
            if want != self.s["start_with_windows"]:
                try:
                    set_autostart(want)
                    self.s["start_with_windows"] = want
                    self.log(tr("autostart_set", v=tr("yes") if want else tr("no")))
                except Exception as e:
                    self.log(tr("autostart_err", e=e))
            save_settings(self.s)
            self.apply_watch()

        def apply_watch(self):
            self.timer.stop()
            if self.s["auto_watch"]:
                self.timer.start(int(self.s["interval"]) * 1000)

        def set_stats(self, st):
            for k, w in self.stat.items():
                v = st.get(k, 0)
                w.setText(f"{v / 1e9:.0f} GB" if k == "size" else str(v))

        def load_last_stats(self):
            try:
                with open(os.path.join(out_dir_for(self.s), "data.json"), "r", encoding="utf-8") as f:
                    self.set_stats(json.load(f)["stats"])
            except Exception:
                pass

        def busy(self):
            return self.worker is not None and self.worker.isRunning()

        def start(self, fn, on_done):
            if self.busy():
                return False
            self.scan_btn.setEnabled(False)
            self.pb.setRange(0, 100)
            self.worker = Worker(fn)
            self.worker.log.connect(self.log)
            self.worker.prog.connect(self.prog)
            self.worker.done.connect(on_done)
            self.worker.start()
            return True

        # ---------- actions
        def scan(self):
            settings = dict(self.s)

            def job(log, prog):
                sig = signature(settings["root"])
                r = Scanner(settings, log, prog, TitleDB(log, prog)).run()
                return sig, r
            self.start(job, self.scan_done)

        def scan_done(self, r, err):
            self.scan_btn.setEnabled(True)
            self.pb.setRange(0, 100)
            self.pb.setValue(100 if not err else 0)
            if err:
                self.pb_lbl.setText(tr("error"))
                self.log(f"❌ {err}")
                return
            sig, (result, new_games) = r
            self.last_sig = sig
            self.pb_lbl.setText(tr("last_scan", t=time.strftime("%H:%M:%S")))
            self.set_stats(result["stats"])
            if new_games:
                msg = ", ".join(new_games[:5]) + ("…" if len(new_games) > 5 else "")
                self.log(tr("new_items", m=msg))
                self.tray.showMessage(APP_NAME, tr("cat_updated", m=msg),
                                      QtWidgets.QSystemTrayIcon.MessageIcon.Information, 6000)

        def update_db(self):
            settings = dict(self.s)
            settings["_refresh_roms"] = True

            def job(log, prog):
                TitleDB(log, prog).ensure(force=True)
                return Scanner(settings, log, prog).run()
            self.start(job, lambda r, e: self.scan_done((signature(settings["root"]), r) if r else None, e))

        def watch_tick(self):
            if self.busy():
                return
            root = self.s["root"]

            def check():
                self.sig_ready.emit(signature(root))
            threading.Thread(target=check, daemon=True).start()

        def on_sig(self, sig):
            if sig is None or sig == self.last_sig:
                self.pending_sig = None
                return
            # περιμένουμε δύο ίδιους ελέγχους (το αρχείο να έχει τελειώσει την αντιγραφή)
            if sig == self.pending_sig:
                self.log(tr("w_scan"))
                self.pending_sig = None
                self.scan()
            else:
                if self.pending_sig is None:
                    self.log(tr("w_wait"))
                self.pending_sig = sig

        def open_site(self):
            p = os.path.join(out_dir_for(self.s), "index.html")
            if os.path.exists(p):
                QtGui.QDesktopServices.openUrl(QtCore.QUrl.fromLocalFile(p))
            else:
                self.log(tr("no_cat"))

        def open_romslab(self):
            p = os.path.join(out_dir_for(self.s), "romslab.html")
            if os.path.exists(p):
                QtGui.QDesktopServices.openUrl(QtCore.QUrl.fromLocalFile(p))
            else:
                self.log(tr("rl_no_cat"))

        def open_pdf(self):
            p = os.path.join(out_dir_for(self.s), "index.html")
            if not os.path.exists(p):
                self.log(tr("no_cat"))
                return
            u = QtCore.QUrl.fromLocalFile(p)
            u.setQuery("pdf=1")
            self.log(tr("pdf_open"))
            QtGui.QDesktopServices.openUrl(u)

        def show_normal(self):
            self.show()
            self.setWindowState(self.windowState() & ~Qt.WindowState.WindowMinimized)
            self.raise_()
            self.activateWindow()

        def _notify(self, msg):
            try:
                self.tray.showMessage(APP_NAME, msg, QtWidgets.QSystemTrayIcon.MessageIcon.Information, 6000)
            except Exception:
                pass

        def quit_app(self):
            try:
                self.bridge.stop()
            except Exception:
                pass
            self.tray.hide()
            QtWidgets.QApplication.quit()

        def closeEvent(self, e):
            if self.s["minimize_to_tray"]:
                e.ignore()
                self.hide()
                self.tray.showMessage(APP_NAME, tr("still_tray"),
                                      QtWidgets.QSystemTrayIcon.MessageIcon.Information, 3000)
            else:
                self.quit_app()

    app = QtWidgets.QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    lock = QtCore.QLockFile(os.path.join(data_dir(), "app.lock"))
    if not lock.tryLock(100):
        QtWidgets.QMessageBox.information(None, APP_NAME, tr("running", app=APP_NAME))
        return
    w = Main()
    if not start_in_tray:
        w.show()
    sys.exit(app.exec())


def set_autostart(enable):
    if os.name != "nt":
        raise RuntimeError(tr("win_only"))
    import winreg
    exe = sys.executable
    if exe.lower().endswith("python.exe"):
        exe = exe[:-len("python.exe")] + "pythonw.exe"
    cmd = f'"{exe}" "{os.path.abspath(sys.argv[0])}" --tray'
    k = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_SET_VALUE)
    if enable:
        winreg.SetValueEx(k, APP_NAME, 0, winreg.REG_SZ, cmd)
    else:
        try:
            winreg.DeleteValue(k, APP_NAME)
        except FileNotFoundError:
            pass
    winreg.CloseKey(k)


# --------------------------------------------------------------------------------------
# 7. Εκκίνηση
#    SwitchShelf.pyw                    -> γραφικό περιβάλλον
#    SwitchShelf.pyw --tray             -> κρυφά στο tray (για εκκίνηση με τα Windows)
#    python SwitchShelf.pyw --scan Z:\  -> σάρωση χωρίς παράθυρο (π.χ. Task Scheduler / NAS)
# --------------------------------------------------------------------------------------
if __name__ == "__main__":
    def _arg(name):
        if name in sys.argv:
            k = sys.argv.index(name)
            if k + 1 < len(sys.argv) and not sys.argv[k + 1].startswith("--"):
                return sys.argv[k + 1]
        return None
    s = load_settings()
    if _arg("--out"):
        s["out_dir"] = _arg("--out")
    if _arg("--sync-dir"):
        s["sync_dir"] = _arg("--sync-dir")
    if _arg("--sync-key"):
        s["sync_key"] = _arg("--sync-key")
    if "--no-push" in sys.argv:
        s["sync_push"] = False
    if "--sync-only" in sys.argv:
        set_lang(_arg("--lang") or s.get("lang") or "")
        p = os.path.join(out_dir_for(s), "data.json")
        try:
            with open(p, "r", encoding="utf-8") as f:
                res = json.load(f)
        except Exception:
            print(tr("sync_nodata"))
            sys.exit(1)
        ok = sync_library(s, res, lambda m: print(m, flush=True))
        sys.exit(0 if ok else 1)
    if "--scan" in sys.argv:
        i = sys.argv.index("--scan")
        set_lang(_arg("--lang") or s.get("lang") or "")
        if len(sys.argv) > i + 1 and not sys.argv[i + 1].startswith("--"):
            s["root"] = sys.argv[i + 1]
        Scanner(s).run()
    else:
        run_gui(start_in_tray="--tray" in sys.argv)
