# -*- coding: utf-8 -*-
"""
SwitchShelf - Κατάλογος παιχνιδιών Nintendo Switch (backups) σε HTML5
Σαρώνει έναν φάκελο (π.χ. Z:\\ του NAS) για .nsp/.nsz/.xci/.xcz, βρίσκει Base / Update / DLC,
κατεβάζει στοιχεία από το δωρεάν titledb (github.com/blawar/titledb) και φτιάχνει site καταλόγου.

Developer : Nikolaos K. Paridis (aka nikkpap)
Team      : ALU DEV TEAM
"""
APP_NAME = "SwitchShelf"
APP_VERSION = "1.2.0"
APP_CREDIT = "Nikolaos K. Paridis (aka nikkpap)"
APP_TEAM = "ALU DEV TEAM"

import os, sys, re, json, time, gzip, struct, threading, unicodedata, difflib, urllib.request, shutil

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
  "db_ok": "✓ Βάση τίτλων ενημερώθηκε ({n} τίτλοι)",
  "ver_dl": "⬆ Έλεγχος για νέα updates (ημερήσιος)…", "ver_ok": "✓ Η λίστα updates ενημερώθηκε", "read_fail": "  ⚠ Ανάγνωση απέτυχε: {fn} ({e})",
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
 },
 "en": {
  "db_fail": "⚠ Could not download the title database: {e}", "db_names_only": "  Scanning will use file names only.",
  "db_dl": "⬇ Downloading title database (titledb)… (once a week, ~180MB)", "db_reg": "  ✓ {reg}: +{n} titles",
  "db_ok": "✓ Title database updated ({n} titles)",
  "ver_dl": "⬆ Checking for new updates (daily)…", "ver_ok": "✓ Update list refreshed", "read_fail": "  ⚠ Could not read: {fn} ({e})",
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
        else:
            self.refresh_versions()
        self.load()

    def versions_age_days(self):
        try:
            return (time.time() - os.path.getmtime(self.ver_path)) / 86400
        except OSError:
            return None

    def refresh_versions(self, max_age_days=1):
        """Η λίστα εκδόσεων (updates) είναι μικρή (~2MB): ελέγχεται κάθε μέρα.
        The versions list is small (~2MB): checked daily for new updates."""
        age = self.versions_age_days()
        if age is not None and age < max_age_days:
            return
        try:
            self.log(tr("ver_dl"))
            vers = json.loads(http_get(TDB_URL + "versions.json", self.progress, "versions.json"))
            with open(self.ver_path + ".tmp", "w", encoding="utf-8") as f:
                json.dump(vers, f, separators=(",", ":"))
            os.replace(self.ver_path + ".tmp", self.ver_path)
            self.log(tr("ver_ok"))
        except Exception as e:
            self.log(tr("db_fail", e=e))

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
                "flags": flags,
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
                  "dbDate": int(os.path.getmtime(self.db.ver_path)) if os.path.exists(self.db.ver_path) else None,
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


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{{APP}}</title>
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E%3Crect x='4' y='6' width='26' height='52' rx='12' fill='%2300c3e3'/%3E%3Crect x='34' y='6' width='26' height='52' rx='12' fill='%23e60012'/%3E%3Ccircle cx='17' cy='21' r='5' fill='white'/%3E%3Ccircle cx='47' cy='43' r='5' fill='white'/%3E%3C/svg%3E">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;500&display=swap" rel="stylesheet">
<script>(function(){var t="auto";try{t=localStorage.getItem("ss_theme")||"auto"}catch(e){}document.documentElement.setAttribute("data-theme",t)})();</script>
<style>
:root{
  color-scheme:dark;
  --bg:#0b0d12; --bg2:#11141b; --card:#161a23; --card2:#1d2230; --line:#262d3b; --hov:#3a4660;
  --txt:#eceef4; --soft:#c7cdda; --mut:#8a92a6; --dim:#58617a;
  --red:#e60012; --red2:#ff2a3a; --blue:#00c3e3; --green:#2fd27a; --amber:#ffb020; --violet:#a08bff; --pink:#ff4d8d;
  --hdr:rgba(11,13,18,.80); --shadow:rgba(0,0,0,.45); --ov:rgba(4,6,10,.72); --glow:.13;
  --heroMid:rgba(17,20,27,.66);
  --r:16px; --mono:"JetBrains Mono",Consolas,ui-monospace,monospace;
  --font:"Inter","Segoe UI Variable Text","Segoe UI",system-ui,-apple-system,Roboto,"Noto Sans",sans-serif;
}
:root[data-theme="light"]{color-scheme:light;
  --bg:#f3f5f9; --bg2:#ffffff; --card:#ffffff; --card2:#eef1f6; --line:#e0e4ec; --hov:#b9c2d3;
  --txt:#141821; --soft:#3b4252; --mut:#677085; --dim:#a3abbd;
  --red:#e60012; --red2:#c8000f; --blue:#0091ad; --green:#12a150; --amber:#bd7400; --violet:#6b4cf0; --pink:#d42a68;
  --hdr:rgba(243,245,249,.84); --shadow:rgba(28,38,60,.14); --ov:rgba(22,28,40,.45); --glow:.08;
  --heroMid:rgba(255,255,255,.72);}
@media (prefers-color-scheme: light){:root[data-theme="auto"]{color-scheme:light;
  --bg:#f3f5f9; --bg2:#ffffff; --card:#ffffff; --card2:#eef1f6; --line:#e0e4ec; --hov:#b9c2d3;
  --txt:#141821; --soft:#3b4252; --mut:#677085; --dim:#a3abbd;
  --red:#e60012; --red2:#c8000f; --blue:#0091ad; --green:#12a150; --amber:#bd7400; --violet:#6b4cf0; --pink:#d42a68;
  --hdr:rgba(243,245,249,.84); --shadow:rgba(28,38,60,.14); --ov:rgba(22,28,40,.45); --glow:.08;
  --heroMid:rgba(255,255,255,.72);}}
*{box-sizing:border-box}
html,body{margin:0;background:var(--bg);color:var(--txt);font-family:var(--font);font-feature-settings:"cv11","ss01";-webkit-font-smoothing:antialiased;transition:background .25s,color .25s}
button,input,select{font-family:inherit}
.stat b,.pill .v,.meta .row,.lrow .s,.tab .n,.chip .c{font-variant-numeric:tabular-nums}
a{color:var(--blue)}
body::before{content:"";position:fixed;inset:0;pointer-events:none;z-index:-1;
  background:radial-gradient(900px 500px at 0% -10%,rgba(0,195,227,var(--glow)),transparent 60%),radial-gradient(900px 500px at 100% -10%,rgba(230,0,18,var(--glow)),transparent 60%)}
header{position:sticky;top:0;z-index:20;backdrop-filter:blur(14px);background:var(--hdr);border-bottom:1px solid var(--line)}
.wrap{max-width:1500px;margin:0 auto;padding:0 22px}
.top{display:flex;align-items:center;gap:16px;padding:14px 0}
.logo{display:flex;align-items:center;gap:12px;font-weight:800;font-size:22px;letter-spacing:-.02em;white-space:nowrap}
.logo .jc{display:flex;gap:3px}.logo .jc i{width:13px;height:28px;border-radius:7px;display:block}
.logo .jc i:first-child{background:var(--blue)}.logo .jc i:last-child{background:var(--red)}
.logo small{display:block;font-size:11px;color:var(--mut);font-weight:500;letter-spacing:0}
.search{flex:1;position:relative;max-width:620px;margin-left:auto}
.search input{width:100%;background:var(--card);border:1px solid var(--line);color:var(--txt);border-radius:12px;padding:11px 14px 11px 40px;font-size:15px;outline:none;transition:.15s}
.search input:focus{border-color:var(--blue);box-shadow:0 0 0 3px rgba(0,195,227,.15)}
.search svg{position:absolute;left:13px;top:50%;transform:translateY(-50%);opacity:.55}
.search kbd{position:absolute;right:10px;top:50%;transform:translateY(-50%);font-size:11px;color:var(--mut);border:1px solid var(--line);border-radius:6px;padding:1px 6px}
select{background:var(--card);border:1px solid var(--line);color:var(--txt);border-radius:12px;padding:10px 12px;font-size:14px;outline:none}
.viewbtn{background:var(--card);border:1px solid var(--line);color:var(--txt);border-radius:12px;padding:9px 12px;cursor:pointer}
.viewbtn.on{border-color:var(--blue);color:var(--blue)}
.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin:20px 0 6px}
.stat{background:linear-gradient(180deg,var(--card),var(--bg2));border:1px solid var(--line);border-radius:var(--r);padding:14px 16px;cursor:pointer;transition:.15s}
.stat:hover{transform:translateY(-2px);border-color:var(--hov)}
.stat b{display:block;font-size:28px;font-weight:800;letter-spacing:-.02em}
.stat span{color:var(--mut);font-size:13px}
.stat.g b{color:var(--green)}.stat.a b{color:var(--amber)}.stat.v b{color:var(--violet)}.stat.r b{color:var(--pink)}.stat.bl b{color:var(--blue)}
.tabs{display:flex;gap:6px;margin:18px 0 10px;border-bottom:1px solid var(--line);overflow-x:auto;scrollbar-width:none}.tabs::-webkit-scrollbar{display:none}.tab{white-space:nowrap;flex:none}
.tab{background:none;border:none;color:var(--mut);padding:10px 14px;font-size:15px;cursor:pointer;border-bottom:2px solid transparent;margin-bottom:-1px}
.tab.on{color:var(--txt);border-color:var(--red);font-weight:600}
.tab .n{background:var(--card2);border-radius:20px;padding:1px 8px;font-size:12px;margin-left:6px;color:var(--mut)}
.chips{display:flex;flex-wrap:wrap;gap:8px;margin:12px 0 18px}
.chip{background:var(--card);border:1px solid var(--line);color:var(--txt);border-radius:30px;padding:7px 14px;font-size:13.5px;cursor:pointer;transition:.12s;user-select:none}
.chip:hover{border-color:var(--hov)}
.chip.on{background:var(--txt);color:var(--bg);border-color:var(--txt);font-weight:600}
.chip .c{opacity:.6;margin-left:4px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(190px,1fr));gap:18px;padding-bottom:40px}
.card{background:var(--card);border:1px solid var(--line);border-radius:var(--r);overflow:hidden;cursor:pointer;transition:transform .18s, box-shadow .18s, border-color .18s;position:relative;display:flex;flex-direction:column}
.card:hover{transform:translateY(-4px);box-shadow:0 14px 34px var(--shadow);border-color:var(--hov)}
.cover{aspect-ratio:1/1;background:var(--card2);position:relative;overflow:hidden}
.cover img{width:100%;height:100%;object-fit:cover;display:block;transition:transform .35s}
.card:hover .cover img{transform:scale(1.05)}
.ph{width:100%;height:100%;display:flex;align-items:center;justify-content:center;font-size:44px;font-weight:800;color:rgba(255,255,255,.85);background:linear-gradient(135deg,#00c3e3,#e60012)}
.tl{position:absolute;top:8px;left:8px;display:flex;flex-direction:column;gap:5px;align-items:flex-start}
.tr{position:absolute;top:8px;right:8px}
.b{font-size:11.5px;font-weight:700;padding:3px 8px;border-radius:7px;backdrop-filter:blur(8px);white-space:nowrap;letter-spacing:.2px}
.b.upd{background:rgba(47,210,122,.92);color:#04150b}
.b.old{background:rgba(255,176,32,.95);color:#1d1300}
.b.noupd{background:rgba(20,24,33,.85);color:#aab2c5;border:1px solid rgba(255,255,255,.12)}
.b.dlc{background:rgba(124,92,255,.95);color:#fff}
.b.new{background:var(--red);color:#fff}
.b.nob{background:rgba(255,77,141,.95);color:#fff}
.b.fmt{background:rgba(0,0,0,.6);color:#fff}
.meta{padding:11px 12px 12px;display:flex;flex-direction:column;gap:4px;flex:1}
.meta h3{margin:0;font-size:14.5px;line-height:1.28;font-weight:650;letter-spacing:-.01em;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.meta .pub{color:var(--mut);font-size:12.5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.meta .row{display:flex;justify-content:space-between;color:var(--mut);font-size:12px;margin-top:auto;padding-top:6px}
.warn-dot{position:absolute;bottom:8px;right:8px;background:var(--pink);color:#fff;border-radius:20px;font-size:11px;font-weight:700;padding:2px 7px}
/* λίστα */
.list{display:flex;flex-direction:column;gap:6px;padding-bottom:40px}
.lrow{display:grid;grid-template-columns:52px 1fr 170px 160px 140px 90px;gap:14px;align-items:center;background:var(--card);border:1px solid var(--line);border-radius:12px;padding:8px 12px;cursor:pointer}
.lrow:hover{border-color:var(--hov)}
.lrow img,.lrow .ph{width:52px;height:52px;border-radius:9px;object-fit:cover;font-size:18px}
.lrow .t{font-weight:600}.lrow .s{color:var(--mut);font-size:12.5px}
/* modal */
.ov{position:fixed;inset:0;background:var(--ov);backdrop-filter:blur(6px);z-index:50;display:none;align-items:flex-start;justify-content:center;overflow:auto;padding:40px 16px}
.ov.on{display:flex}
.modal{width:min(1120px,100%);min-width:0;background:var(--bg2);border:1px solid var(--line);border-radius:22px;overflow:hidden;animation:pop .18s ease-out;box-shadow:0 30px 80px var(--shadow)}
@keyframes pop{from{transform:translateY(14px) scale(.98);opacity:0}to{transform:none;opacity:1}}
.hero{position:relative;min-height:220px;background:var(--card2) center/cover no-repeat}
.hero::after{content:"";position:absolute;inset:0;background:linear-gradient(180deg,rgba(0,0,0,.05) 0%,var(--heroMid) 58%,var(--bg2) 100%)}
.hero .in{position:relative;z-index:1;display:flex;gap:22px;align-items:flex-end;padding:90px 28px 18px;min-width:0}
.hero .in>div{min-width:0}.hero h2{overflow-wrap:anywhere}
.hero img.ic{width:150px;height:150px;border-radius:18px;box-shadow:0 10px 30px rgba(0,0,0,.6);object-fit:cover;flex:none}
.hero .ph{width:150px;height:150px;border-radius:18px;flex:none}
.hero h2{margin:0 0 6px;font-size:30px;line-height:1.15;letter-spacing:-.02em}
.hero .sub{color:var(--soft);font-size:14px}
.x{position:absolute;top:14px;right:14px;z-index:3;width:38px;height:38px;border-radius:50%;border:none;background:rgba(0,0,0,.55);color:#fff;font-size:20px;cursor:pointer}
.mb{padding:8px 28px 28px;display:grid;grid-template-columns:minmax(0,1.35fr) minmax(0,1fr);gap:26px}
.mb>div{min-width:0}
.sec{min-width:0;background:var(--card);border:1px solid var(--line);border-radius:16px;padding:16px 18px;margin-bottom:16px}
.sec h4{margin:0 0 12px;font-size:13px;text-transform:uppercase;letter-spacing:1px;color:var(--mut);display:flex;align-items:center;gap:8px}
.st3{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;margin-bottom:16px}
.pill{min-width:0}.pill .v{overflow-wrap:anywhere}
.pill{border-radius:14px;padding:12px 14px;border:1px solid var(--line);background:var(--card)}
.pill .k{font-size:12px;color:var(--mut)}.pill .v{font-size:17px;font-weight:700;margin-top:3px}
.pill.ok{border-color:rgba(47,210,122,.45);background:rgba(47,210,122,.08)}.pill.ok .v{color:var(--green)}
.pill.wa{border-color:rgba(255,176,32,.45);background:rgba(255,176,32,.08)}.pill.wa .v{color:var(--amber)}
.pill.no{border-color:rgba(255,77,141,.4);background:rgba(255,77,141,.07)}.pill.no .v{color:var(--pink)}
.pill.vi{border-color:rgba(155,123,255,.45);background:rgba(155,123,255,.08)}.pill.vi .v{color:var(--violet)}
.desc{overflow-wrap:anywhere;color:var(--soft);line-height:1.6;font-size:14.5px;white-space:pre-line;max-height:260px;overflow:auto}
.kv{display:grid;grid-template-columns:max-content minmax(0,1fr);gap:7px 14px;font-size:14px}
.kv>div{min-width:0;overflow-wrap:anywhere}
.kv div:nth-child(odd){color:var(--mut)}
.tags{display:flex;flex-wrap:wrap;gap:6px}.tag{background:var(--card2);border-radius:8px;padding:3px 9px;font-size:12.5px}
.files{display:flex;flex-direction:column;gap:6px}
.file{display:flex;flex-wrap:wrap;gap:8px 10px;align-items:center;min-width:0;background:var(--bg2);border:1px solid var(--line);border-radius:10px;padding:8px 10px;font-size:12.5px}
.file .p{flex:1 1 220px;min-width:0;word-break:break-all;font-family:var(--mono);color:var(--soft)}
.file .z{color:var(--mut);white-space:nowrap}
.cp{background:none;border:1px solid var(--line);color:var(--mut);border-radius:7px;cursor:pointer;font-size:12px;padding:3px 7px}
.cp:hover{color:var(--txt);border-color:var(--blue)}
.dl{display:flex;align-items:center;gap:10px;padding:7px 0;border-bottom:1px dashed var(--line);font-size:14px}
.dl:last-child{border:none}
.dl .ok{color:var(--green);font-weight:700;width:18px}.dl .mi{color:var(--dim);width:18px}
.dl.missing{color:var(--mut)}
.shots{display:flex;gap:10px;overflow-x:auto;padding-bottom:6px;scroll-snap-type:x mandatory;max-width:100%;overscroll-behavior-x:contain}
.shots img{flex:none;height:150px;max-width:85%;object-fit:cover;border-radius:10px;scroll-snap-align:start;cursor:zoom-in}
.prob{display:flex;gap:12px;align-items:flex-start;background:var(--card);border:1px solid var(--line);border-left:4px solid var(--pink);border-radius:12px;padding:11px 14px;margin-bottom:8px}
.prob.oldupd{border-left-color:var(--amber)}.prob.misplaced{border-left-color:var(--blue)}.prob.duplicate{border-left-color:var(--violet)}
.prob .m{font-weight:600;font-size:14px}.prob .p{font-family:var(--mono);font-size:12.5px;color:var(--mut);word-break:break-all;margin-top:3px}
.prob .g{color:var(--blue);cursor:pointer;font-size:13px}
.empty{text-align:center;color:var(--mut);padding:60px 0;font-size:16px}
footer{color:var(--mut);font-size:12.5px;text-align:center;padding:26px 0 34px;border-top:1px solid var(--line);margin-top:10px}
.lb{position:fixed;inset:0;background:rgba(0,0,0,.92);z-index:70;display:none;align-items:center;justify-content:center;cursor:zoom-out}
.lb.on{display:flex}.lb img{max-width:94vw;max-height:92vh;border-radius:10px}
.toast{position:fixed;bottom:22px;left:50%;transform:translateX(-50%) translateY(80px);background:var(--card2);border:1px solid var(--line);padding:10px 18px;border-radius:12px;transition:.25s;z-index:90}
.toast.on{transform:translateX(-50%)}
.thm{display:flex;background:var(--card);border:1px solid var(--line);border-radius:12px;padding:3px;gap:2px}
.thm button{background:none;border:none;color:var(--mut);width:34px;height:32px;border-radius:9px;cursor:pointer;display:flex;align-items:center;justify-content:center;transition:.15s}
.thm button:hover{color:var(--txt)}
.thm button.on{background:var(--card2);color:var(--txt);box-shadow:0 1px 3px var(--shadow)}
#lng button{font-size:12px;font-weight:700;letter-spacing:.3px;width:38px}
.ctrls{display:flex;align-items:center;gap:10px;flex:none}
.pdfw{position:relative}
.pdfbtn{background:var(--red);border:none;color:#fff;font-weight:700;border-radius:12px;padding:10px 14px;cursor:pointer;white-space:nowrap}
.pdfbtn:hover{background:var(--red2)}
.pdfm{display:none;position:absolute;right:0;top:calc(100% + 8px);background:var(--card2);border:1px solid var(--line);border-radius:14px;padding:8px;width:280px;box-shadow:0 18px 40px var(--shadow);z-index:30}
.pdfm.on{display:block}
.pdfm button{display:block;width:100%;text-align:left;background:none;border:none;color:var(--txt);padding:10px 12px;border-radius:9px;cursor:pointer;font-size:14px}
.pdfm button:hover{background:var(--card)}
.pdfm label{display:flex;gap:8px;align-items:center;padding:7px 12px;font-size:13px;color:var(--mut);cursor:pointer}
.pdfh{border-top:1px solid var(--line);margin-top:6px;padding:9px 12px 4px;font-size:12px;color:var(--mut)}
.usum{display:flex;flex-wrap:wrap;justify-content:space-between;gap:8px 20px;align-items:baseline;background:var(--card);border:1px solid var(--line);border-radius:14px;padding:14px 18px;margin:16px 0 4px;font-weight:600}
.usum .s,.urow .s{color:var(--mut);font-size:12.5px;font-weight:400}
.uh{margin:24px 0 10px;font-size:17px}.uh span{color:var(--mut);font-weight:400}
.urow{display:grid;grid-template-columns:52px minmax(0,1fr) 190px minmax(0,1.1fr);gap:14px;align-items:center;background:var(--card);border:1px solid var(--line);border-radius:12px;padding:8px 14px;margin-bottom:6px;cursor:pointer;transition:.12s}
.urow:hover{border-color:var(--hov)}
.urow img,.urow .ph{width:52px;height:52px;border-radius:9px;object-fit:cover;font-size:18px}
.urow .t{font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.urow .un .s{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.um{display:flex;align-items:center;gap:8px}
.uv{font-weight:800;font-size:15px;padding:3px 10px;border-radius:8px;background:var(--card2);font-variant-numeric:tabular-nums}
.uv.old{color:var(--amber)}.uv.new{color:var(--green)}.uv.no{color:var(--mut)}
.ua{color:var(--mut)}
.uw{font-weight:600;color:var(--amber);font-size:13.5px}
.ul{overflow:hidden;text-overflow:ellipsis;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical}
@media (max-width:820px){.urow{grid-template-columns:44px minmax(0,1fr) auto;padding:8px 10px}.urow .ur{grid-column:2 / -1}.urow img,.urow .ph{width:44px;height:44px}}
#printArea{display:none}
@media print{
  @page{size:A4;margin:11mm 10mm}
  html,body{background:#fff!important;color:#111!important}
  body::before{display:none}
  body>*:not(#printArea){display:none!important}
  #printArea{display:block;font-family:"Inter","Segoe UI",Arial,sans-serif;font-size:9.5pt;color:#111}
  #printArea *{-webkit-print-color-adjust:exact;print-color-adjust:exact}
}
.pa-h{display:flex;align-items:center;gap:12px;border-bottom:3px solid #e60012;padding-bottom:8px;margin-bottom:8px}
.pa-h .jc{display:flex;gap:2px}.pa-h .jc i{width:9px;height:22px;border-radius:5px;display:block}
.pa-h h1{margin:0;font-size:17pt}.pa-h .d{margin-left:auto;text-align:right;color:#555;font-size:8.5pt}
.pa-st{display:flex;gap:6px;margin:8px 0 12px}
.pa-st div{flex:1;border:1px solid #ddd;border-radius:8px;padding:5px 8px}
.pa-st b{display:block;font-size:13pt}.pa-st span{color:#666;font-size:7.5pt}
.pa-t{width:100%;border-collapse:collapse}
.pa-t th{background:#f1f3f7;text-align:left;font-size:7.5pt;text-transform:uppercase;letter-spacing:.4px;color:#555;padding:5px;border-bottom:1px solid #ccc}
.pa-t thead{display:table-header-group}
.pa-t td{padding:4px 5px;border-bottom:1px solid #e6e6e6;vertical-align:top}
.pa-t td:last-child,.pa-t td:nth-child(n+3){white-space:nowrap}
.pa-t tr{break-inside:avoid;page-break-inside:avoid}
.pa-t img,.pa-t .pph{width:38px;height:38px;border-radius:6px;object-fit:cover;display:block}
.pa-t .pph{background:linear-gradient(135deg,#00c3e3,#e60012);color:#fff;font-weight:800;font-size:10pt;display:flex;align-items:center;justify-content:center}
.pa-n{font-weight:700;font-size:9.5pt}.pa-s{color:#666;font-size:7.5pt}
.pa-ok{color:#14833f;font-weight:700}.pa-wa{color:#b86e00;font-weight:700}.pa-no{color:#c4184f;font-weight:700}.pa-mu{color:#999}
.pa-dl{margin-top:3px;font-size:7.5pt;color:#444;line-height:1.35}
.pa-dl .m{color:#aaa}
.pa-pb{break-before:page;page-break-before:always}
.pa-pb h2{font-size:13pt;border-bottom:2px solid #e60012;padding-bottom:4px}
.pa-pr{border-left:3px solid #c4184f;padding:4px 8px;margin:4px 0;break-inside:avoid}
.pa-pr .p{font-family:var(--mono);font-size:7.5pt;color:#666;word-break:break-all}
.pa-f{margin-top:10px;color:#888;font-size:7.5pt;text-align:center}
@media (max-width:1100px){.mb{grid-template-columns:minmax(0,1fr)}}
@media (max-width:820px){header{position:relative}
 .top{flex-wrap:wrap;gap:10px;padding:12px 0}.logo{flex:1 1 auto;font-size:19px}
 .ctrls{order:3;flex-basis:100%;overflow-x:auto;scrollbar-width:none;gap:8px;padding-bottom:2px}.ctrls::-webkit-scrollbar{display:none}
 .ctrls>*{flex:none}#sort{max-width:170px}
 .pdfm{position:fixed;left:12px;right:12px;bottom:12px;top:auto;width:auto}
 .search{order:2}
 .ov{padding:0}.modal{border-radius:0;min-height:100vh;border:none}.mb{padding:8px 14px 20px}.hero .in{padding-left:16px;padding-right:16px}
 .shots img{height:120px}.kv{font-size:13.5px}
 .grid{grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:12px}.stats{grid-template-columns:repeat(2,1fr)}.wrap{padding:0 12px}.thm button{width:30px}
 .mb{grid-template-columns:1fr}.hero .in{flex-direction:column;align-items:flex-start;padding-top:60px}.hero img.ic,.hero .ph{width:110px;height:110px}
 .top{flex-wrap:wrap}.search{order:3;max-width:none;flex-basis:100%}.lrow{grid-template-columns:52px 1fr 100px}.lrow .hide{display:none}.st3{grid-template-columns:1fr 1fr}}
@media (max-width:480px){.grid{grid-template-columns:repeat(2,minmax(0,1fr))}.hero h2{font-size:22px}.st3{grid-template-columns:1fr}.stat b{font-size:22px}}
</style>
</head>
<body>
<header><div class="wrap"><div class="top">
  <div class="logo"><div class="jc"><i></i><i></i></div><div>{{APP}}<small id="gen"></small></div></div>
  <div class="search"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>
    <input id="q" data-ph="search" autocomplete="off"><kbd>/</kbd></div>
  <div class="ctrls">
  <select id="sort">
    <option value="name" data-i="s_name"></option>
    <option value="added" data-i="s_added"></option>
    <option value="release" data-i="s_release"></option>
    <option value="size" data-i="s_size"></option>
    <option value="dlc" data-i="s_dlc"></option>
  </select>
  <button class="viewbtn on" id="vGrid" data-ti="grid">▦</button>
  <button class="viewbtn" id="vList" data-ti="list">☰</button>
  <div class="thm" id="lng">
    <button data-l="el" title="Ελληνικά">ΕΛ</button>
    <button data-l="en" title="English">EN</button>
  </div>
  <div class="thm" id="thm">
    <button data-t="auto" data-ti="th_auto"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="9"/><path d="M12 3a9 9 0 0 0 0 18z" fill="currentColor"/></svg></button>
    <button data-t="light" data-ti="th_light"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg></button>
    <button data-t="dark" data-ti="th_dark"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/></svg></button>
  </div>
  <div class="pdfw"><button class="pdfbtn" id="pdfBtn" data-ti="pdf_t">📄 PDF</button>
    <div class="pdfm" id="pdfMenu">
      <button data-pdf="all">📚 <span data-i="pdf_all"></span></button>
      <button data-pdf="view">🔎 <span data-i="pdf_view"></span> <span id="pdfN"></span></button>
      <label><input type="checkbox" id="pdfDlc" checked> <span data-i="pdf_dlc"></span></label>
      <label><input type="checkbox" id="pdfProb" checked> <span data-i="pdf_prob"></span></label>
      <div class="pdfh" data-ih="pdf_hint"></div>
    </div></div>
  </div>
</div></div></header>

<main class="wrap">
  <div class="stats" id="stats"></div>
  <div class="tabs">
    <button class="tab on" data-tab="games">🎮 <span data-i="tab_games"></span><span class="n" id="nG"></span></button>
    <button class="tab" data-tab="updates">⬆️ <span data-i="tab_upd"></span><span class="n" id="nU"></span></button>
    <button class="tab" data-tab="problems">⚠️ <span data-i="tab_prob"></span><span class="n" id="nP"></span></button>
  </div>
  <div id="pGames">
    <div class="chips" id="chips"></div>
    <div id="out"></div>
  </div>
  <div id="pUpdates" style="display:none"></div>
  <div id="pProblems" style="display:none"></div>
</main>
<footer id="foot"></footer>

<div class="ov" id="ov"><div class="modal" id="modal"></div></div>
<div class="lb" id="lb"><img id="lbi" alt=""></div>
<div class="toast" id="toast"></div>
<div id="printArea"></div>

<script src="data.js"></script>
<script>
/* ---------------- i18n ---------------- */
const I18N = {
 el: {
  sub:"Κατάλογος Nintendo Switch", search:"Αναζήτηση τίτλου, εκδότη, Title ID…",
  s_name:"Όνομα (Α→Ω)", s_added:"Πρόσφατα προστέθηκαν", s_release:"Ημ. κυκλοφορίας", s_size:"Μέγεθος", s_dlc:"Περισσότερα DLC",
  grid:"Πλέγμα", list:"Λίστα", th_auto:"Θέμα: Αυτόματο (όπως το σύστημα)", th_light:"Θέμα: Φωτεινό", th_dark:"Θέμα: Σκοτεινό",
  pdf_t:"Αποθήκευση ως PDF", pdf_all:"Όλα τα παιχνίδια", pdf_view:"Μόνο όσα φαίνονται τώρα", pdf_dlc:"Με λίστα DLC", pdf_prob:"Με σελίδα προβλημάτων",
  pdf_hint:"Στο παράθυρο εκτύπωσης διάλεξε<br><b>«Αποθήκευση ως PDF»</b>", pdf_wait:"Ετοιμάζω το PDF…",
  tab_games:"Παιχνίδια", tab_prob:"Προβλήματα",
  st_games:"Παιχνίδια", st_upd:"Με update (τοπικά)", st_old:"Υπάρχει νεότερο update", st_dlc:"Με DLC · {n} DLC", st_prob:"Προβλήματα", st_files:"{n} αρχεία",
  updated:"Ενημέρωση", data_src:"Δεδομένα τίτλων",
  f_all:"Όλα", f_upd:"✅ Με update", f_noupd:"Χωρίς update", f_old:"⚠️ Υπάρχει νεότερο update", f_dlc:"🧩 Με DLC", f_dlcmiss:"Λείπουν DLC",
  f_new:"🆕 Νέα", f_nobase:"Χωρίς Base", f_prob:"Με προβλήματα",
  b_new:"ΝΕΟ", b_nobase:"ΧΩΡΙΣ BASE", b_noupd:"✗ Χωρίς update", no_upd:"Χωρίς update", nothing:"Δεν βρέθηκε τίποτα 🙃",
  copy:"Αντιγραφή", copied:"Αντιγράφηκε η διαδρομή", path:"Διαδρομή:",
  upd_local:"Update (τοπικά)", newer:"Νεότερο", latest_l:"τελευταίο", not_local:"✗ Δεν υπάρχει τοπικά", available:"Διαθέσιμο", not_released:"Δεν κυκλοφόρησε",
  base_game:"Base παιχνίδι", exists:"✓ Υπάρχει", missing:"✗ Λείπει", dlc_local:"DLC (τοπικά)", of:"από", no_dlc:"Δεν έχει DLC",
  problems:"Προβλήματα", desc:"Περιγραφή", files:"Αρχεία", info:"Στοιχεία", publisher:"Εκδότης", release:"Κυκλοφορία", players:"Παίκτες",
  size_local:"Μέγεθος (τοπικά)", added:"Προστέθηκε", langs:"Γλώσσες", upd_hist:"Ιστορικό update", local:"Τοπικά", latest:"Τελευταίο",
  no_prob:"Κανένα πρόβλημα 🎉 Όλα είναι στη θέση τους.",
  tab_upd:"Updates", u_check:"Τελευταίος έλεγχος για updates", u_sum:"{a} παιχνίδια έχουν νεότερο update · {b} δεν έχουν κανένα update · {c} με DLC που λείπουν",
  u_out:"⚠️ Υπάρχει νεότερο update", u_none:"✗ Δεν έχεις κανένα update", u_dlc:"🧩 Λείπουν DLC", u_behind:"{n} εκδόσεις πίσω", u_behind1:"1 έκδοση πίσω",
  u_have:"Έχεις", u_new:"Νεότερο", u_avail:"Διαθέσιμο", u_ok:"Όλα ενημερωμένα 🎉 Έχεις το τελευταίο update σε όλα τα παιχνίδια.", u_missing:"λείπουν",
  g_misplaced:"📁 Σε λάθος φάκελο", g_duplicate:"♊ Διπλά αρχεία", g_oldupd:"🕰 Παλιά updates (περιττά)", g_nobase:"❓ Update/DLC χωρίς Base", g_unknown:"🔍 Δεν αναγνωρίστηκαν",
  k_misplaced:"Σε λάθος φάκελο", k_duplicate:"Διπλό", k_oldupd:"Παλιό update", k_nobase:"Χωρίς Base", k_unknown:"Άγνωστο",
  m_misplaced:"Είναι {a} αλλά βρίσκεται σε φάκελο {b}", m_dup_same:"Διπλό αρχείο – ίδιο με: {a}", m_dup_diff:"Ίδιο παιχνίδι/έκδοση δύο φορές (διαφορετικό μέγεθος, έλεγξε) – και: {a}",
  m_oldupd:"Παλιό update #{a} (έχεις και το #{b}) – μπορεί να σβηστεί", m_nobase:"Υπάρχει Update/DLC αλλά λείπει το Base παιχνίδι", m_unknown:"Δεν αναγνωρίστηκε (δεν βρέθηκε Title ID ούτε όνομα στη βάση)",
  p_title:"Κατάλογος Nintendo Switch", p_upd:"Ενημέρωση καταλόγου", p_print:"Εκτύπωση", p_games:"Παιχνίδια", p_from:"από", p_withupd:"Με update",
  p_newer:"Νεότερο update διαθέσιμο", p_withdlc:"Με DLC", p_size:"Μέγεθος", p_game:"Παιχνίδι", p_latest:"Τελευταίο", p_no:"✗ Όχι", p_notown:"που δεν έχεις",
  nodata:"Δεν βρέθηκε το data.js – τρέξε πρώτα «Scan» από την εφαρμογή.", locale:"el-GR"
 },
 en: {
  sub:"Nintendo Switch catalog", search:"Search title, publisher, Title ID…",
  s_name:"Name (A→Z)", s_added:"Recently added", s_release:"Release date", s_size:"Size", s_dlc:"Most DLC",
  grid:"Grid", list:"List", th_auto:"Theme: Auto (follow system)", th_light:"Theme: Light", th_dark:"Theme: Dark",
  pdf_t:"Save as PDF", pdf_all:"All games", pdf_view:"Only what is shown now", pdf_dlc:"Include DLC list", pdf_prob:"Include problems page",
  pdf_hint:"In the print window choose<br><b>“Save as PDF”</b>", pdf_wait:"Preparing PDF…",
  tab_games:"Games", tab_prob:"Problems",
  st_games:"Games", st_upd:"With update (local)", st_old:"Newer update available", st_dlc:"With DLC · {n} DLC", st_prob:"Problems", st_files:"{n} files",
  updated:"Updated", data_src:"Title data",
  f_all:"All", f_upd:"✅ With update", f_noupd:"No update", f_old:"⚠️ Newer update available", f_dlc:"🧩 With DLC", f_dlcmiss:"Missing DLC",
  f_new:"🆕 New", f_nobase:"No Base", f_prob:"With problems",
  b_new:"NEW", b_nobase:"NO BASE", b_noupd:"✗ No update", no_upd:"No update", nothing:"Nothing found 🙃",
  copy:"Copy", copied:"Path copied", path:"Path:",
  upd_local:"Update (local)", newer:"Newer", latest_l:"latest", not_local:"✗ Not on disk", available:"Available", not_released:"None released",
  base_game:"Base game", exists:"✓ Present", missing:"✗ Missing", dlc_local:"DLC (local)", of:"of", no_dlc:"No DLC",
  problems:"Problems", desc:"Description", files:"Files", info:"Details", publisher:"Publisher", release:"Release", players:"Players",
  size_local:"Size (local)", added:"Added", langs:"Languages", upd_hist:"Update history", local:"Local", latest:"Latest",
  no_prob:"No problems 🎉 Everything is in its place.",
  tab_upd:"Updates", u_check:"Last update check", u_sum:"{a} games have a newer update · {b} have no update at all · {c} with missing DLC",
  u_out:"⚠️ Newer update available", u_none:"✗ No update on disk", u_dlc:"🧩 Missing DLC", u_behind:"{n} versions behind", u_behind1:"1 version behind",
  u_have:"You have", u_new:"Newest", u_avail:"Available", u_ok:"All up to date 🎉 You have the latest update for every game.", u_missing:"missing",
  g_misplaced:"📁 In the wrong folder", g_duplicate:"♊ Duplicate files", g_oldupd:"🕰 Old updates (redundant)", g_nobase:"❓ Update/DLC without Base", g_unknown:"🔍 Not recognised",
  k_misplaced:"Wrong folder", k_duplicate:"Duplicate", k_oldupd:"Old update", k_nobase:"No Base", k_unknown:"Unknown",
  m_misplaced:"It is {a} but sits in a {b} folder", m_dup_same:"Duplicate file – same as: {a}", m_dup_diff:"Same game/version twice (different size, please check) – also: {a}",
  m_oldupd:"Old update #{a} (you also have #{b}) – can be deleted", m_nobase:"Update/DLC present but the Base game is missing", m_unknown:"Not recognised (no Title ID and no name match in the database)",
  p_title:"Nintendo Switch catalog", p_upd:"Catalog updated", p_print:"Printed", p_games:"Games", p_from:"of", p_withupd:"With update",
  p_newer:"Newer update available", p_withdlc:"With DLC", p_size:"Size", p_game:"Game", p_latest:"Latest", p_no:"✗ No", p_notown:"you don't have",
  nodata:"data.js not found – run “Scan” from the app first.", locale:"en-GB"
 }
};
function localStorageGet(k){ try{return localStorage.getItem(k)}catch(e){return null} }
function localStorageSet(k,v){ try{localStorage.setItem(k,v)}catch(e){} }
let LANG = localStorageGet("ss_lang") || (window.SWITCH_DATA && window.SWITCH_DATA.lang) || ((navigator.language||"en").toLowerCase().startsWith("el") ? "el" : "en");
const T = (k, vars) => { let s = (I18N[LANG]||I18N.en)[k] ?? I18N.en[k] ?? k; if (vars) for (const v in vars) s = s.split("{"+v+"}").join(vars[v]); return s; };
const KIND = {base:"BASE", upd:"UPDATE", dlc:"DLC"};
function pmsg(p){
  if (!p.code) return p.msg;
  const a = p.args || [];
  const map = {misplaced:["m_misplaced",{a:KIND[a[0]]||a[0], b:KIND[a[1]]||a[1]}], dup_same:["m_dup_same",{a:a[0]}], dup_diff:["m_dup_diff",{a:a[0]}],
               oldupd:["m_oldupd",{a:a[0], b:a[1]}], nobase:["m_nobase"], unknown:["m_unknown"]};
  const m = map[p.code]; return m ? T(m[0], m[1]) : p.msg;
}

const D = window.SWITCH_DATA;
const $ = s => document.querySelector(s);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const gb = n => n >= 1e9 ? (n/1e9).toFixed(2)+" GB" : (n/1e6).toFixed(0)+" MB";
const dYMD = n => { if(!n) return "–"; const s=String(n); return s.slice(6,8)+"/"+s.slice(4,6)+"/"+s.slice(0,4); };
const dISO = s => s ? s.split("-").reverse().join("/") : "–";
const dTS = t => { const d=new Date(t*1000), L=T("locale"); return d.toLocaleDateString(L)+" "+d.toLocaleTimeString(L,{hour:"2-digit",minute:"2-digit"}); };
const initials = n => n.replace(/[^A-Za-z0-9 ]/g,"").split(" ").filter(Boolean).slice(0,2).map(w=>w[0]).join("").toUpperCase() || "?";
const NEWDAYS = 14, now = Date.now()/1000;

if (!D) { document.body.innerHTML = '<div class="empty">'+T("nodata")+'</div>'; }

const G = D.games;
G.forEach(g => { g.recent = g.isNew || (now - g.added) < NEWDAYS*86400; g._s = (g.name+" "+(g.publisher||"")+" "+g.id+" "+(g.cats||[]).join(" ")).toLowerCase(); });

const FILTERS = [
  ["all", g=>true], ["upd", g=>g.upd.have], ["noupd", g=>!g.upd.have], ["old", g=>g.upd.outdated],
  ["dlc", g=>g.dlc.have>0], ["dlcmiss", g=>g.dlc.total>g.dlc.have], ["new", g=>g.recent],
  ["nobase", g=>!g.base.have], ["prob", g=>g.problems>0],
];
let st = {f:"all", q:"", sort:"name", view: localStorageGet("ss_view") || "grid", cat:null};

function applyStatic(){
  document.documentElement.lang = LANG;
  document.querySelectorAll("[data-i]").forEach(e => e.textContent = T(e.dataset.i));
  document.querySelectorAll("[data-ih]").forEach(e => e.innerHTML = T(e.dataset.ih));
  document.querySelectorAll("[data-ti]").forEach(e => e.title = T(e.dataset.ti));
  document.querySelectorAll("[data-ph]").forEach(e => e.placeholder = T(e.dataset.ph));
  document.querySelectorAll("#lng button").forEach(b => b.classList.toggle("on", b.dataset.l===LANG));
  document.title = "{{APP}} · " + T("sub");
}

function renderStats(){
  const s = D.stats;
  const items = [["bl",s.games,T("st_games"),"all"],["g",s.withUpd,T("st_upd"),"upd"],["a",s.outdated,T("st_old"),"old"],
    ["v",s.withDlc,T("st_dlc",{n:s.dlcFiles}),"dlc"],["r",s.problems,T("st_prob"),"__p"],["",gb(s.size),T("st_files",{n:s.files}),"all"]];
  $("#stats").innerHTML = items.map(([c,v,l,f])=>`<div class="stat ${c}" data-f="${f}"><b>${v}</b><span>${l}</span></div>`).join("");
  $("#stats").querySelectorAll(".stat").forEach(e=>e.onclick=()=>{ const f=e.dataset.f; if(f==="__p") return tab("problems"); if(f==="old") return tab("updates"); tab("games"); st.f=f; draw(); });
  $("#nG").textContent = s.games; $("#nP").textContent = s.problems;
  $("#gen").textContent = T("updated") + ": " + dTS(D.generated) + " · " + D.root;
  $("#foot").innerHTML = `${esc(D.app)} v${esc(D.version)} · Developer: <b>${esc(D.credit)}</b> · ${esc(D.team)} · ${T("data_src")}: <a href="https://github.com/blawar/titledb" target="_blank">titledb</a> / Nintendo eShop`;
}

function chips(){
  const cats = {};
  G.forEach(g => (g.cats||[]).forEach(c => cats[c]=(cats[c]||0)+1));
  const top = Object.entries(cats).sort((a,b)=>b[1]-a[1]).slice(0,10);
  $("#chips").innerHTML = FILTERS.map(([k,fn])=>{ const n=G.filter(fn).length; return (k!=="all" && !n) ? "" : `<span class="chip ${st.f===k?"on":""}" data-f="${k}">${T("f_"+k)}<span class="c">${n}</span></span>`; }).join("")
    + `<span style="width:1px;background:var(--line);margin:0 4px"></span>`
    + top.map(([c,n])=>`<span class="chip ${st.cat===c?"on":""}" data-c="${esc(c)}">${esc(c)}<span class="c">${n}</span></span>`).join("");
  $("#chips").querySelectorAll(".chip").forEach(e=>e.onclick=()=>{ if(e.dataset.f){st.f=e.dataset.f} else {st.cat = st.cat===e.dataset.c?null:e.dataset.c} draw(); });
}

function cover(g, cls=""){
  const src = g.icon || g.iconRemote;
  const alt = g.iconRemote && g.icon ? ` onerror="this.onerror=null;this.src='${esc(g.iconRemote)}'"` : ` onerror="this.outerHTML='<div class=&quot;ph ${cls}&quot;>${esc(initials(g.name))}</div>'"`;
  return src ? `<img class="${cls}" loading="lazy" src="${esc(src)}" alt=""${alt}>` : `<div class="ph ${cls}">${esc(initials(g.name))}</div>`;
}
function badges(g){
  let b = [];
  if (g.recent) b.push(`<span class="b new">${T("b_new")}</span>`);
  if (!g.base.have) b.push(`<span class="b nob">${T("b_nobase")}</span>`);
  if (g.upd.have) b.push(`<span class="b ${g.upd.outdated?"old":"upd"}">${g.upd.outdated?"⚠ ":"✓ "}UPD #${g.upd.num ?? "?"}${g.upd.outdated?" / #"+g.upd.latestNum:""}</span>`);
  else if (g.upd.latest) b.push(`<span class="b noupd">${T("b_noupd")}</span>`);
  if (g.dlc.have) b.push(`<span class="b dlc">🧩 DLC ${g.dlc.have}/${g.dlc.total}</span>`);
  return b.join("");
}
function fmt(g){ const f=(g.base.files[0]||g.upd.files[0]||{}).fmt; return f?`<span class="b fmt">${f}</span>`:""; }

function filtered(){
  const fn = FILTERS.find(f=>f[0]===st.f)[1];
  const q = st.q.trim().toLowerCase().split(/\s+/).filter(Boolean);
  let L = G.filter(g => fn(g) && (!st.cat || (g.cats||[]).includes(st.cat)) && q.every(w => g._s.includes(w)));
  const S = {name:(a,b)=>a.name.localeCompare(b.name,LANG), added:(a,b)=>b.added-a.added, release:(a,b)=>(b.release||0)-(a.release||0),
             size:(a,b)=>b.size-a.size, dlc:(a,b)=>b.dlc.have-a.dlc.have};
  return L.sort(S[st.sort]);
}

function draw(){
  chips();
  const L = filtered();
  $("#vGrid").classList.toggle("on", st.view==="grid"); $("#vList").classList.toggle("on", st.view==="list");
  if (!L.length) { $("#out").innerHTML = `<div class="empty">${T("nothing")}</div>`; return; }
  if (st.view === "grid") {
    $("#out").innerHTML = `<div class="grid">` + L.map(g=>`
      <div class="card" data-id="${g.id}">
        <div class="cover">${cover(g)}<div class="tl">${badges(g)}</div><div class="tr">${fmt(g)}</div>${g.problems?`<span class="warn-dot" title="${T("problems")}">⚠ ${g.problems}</span>`:""}</div>
        <div class="meta"><h3>${esc(g.name)}</h3><div class="pub">${esc(g.publisher||"—")}</div>
          <div class="row"><span>${gb(g.size)}</span><span>${g.release?String(g.release).slice(0,4):""}</span></div></div>
      </div>`).join("") + `</div>`;
  } else {
    $("#out").innerHTML = `<div class="list">` + L.map(g=>`
      <div class="lrow" data-id="${g.id}">${cover(g)}
        <div><div class="t">${esc(g.name)}</div><div class="s">${esc(g.publisher||"—")} · ${g.id}</div></div>
        <div>${g.upd.have?`<span class="b ${g.upd.outdated?"old":"upd"}">UPD #${g.upd.num ?? "?"}</span>`:`<span class="s">${T("no_upd")}</span>`}</div>
        <div class="hide">${g.dlc.have?`<span class="b dlc">DLC ${g.dlc.have}/${g.dlc.total}</span>`:(g.dlc.total?`<span class="s">0/${g.dlc.total} DLC</span>`:`<span class="s">—</span>`)}</div>
        <div class="s hide">${dYMD(g.release)}</div><div class="s">${gb(g.size)}</div>
      </div>`).join("") + `</div>`;
  }
  $("#out").querySelectorAll("[data-id]").forEach(e=>e.onclick=()=>openGame(e.dataset.id));
}

function fileRows(files){
  if (!files.length) return `<div class="s" style="color:var(--mut)">—</div>`;
  return `<div class="files">` + files.map(f=>`<div class="file"><span class="b fmt">${esc(f.fmt)}</span><span class="p">${esc(f.path)}</span>
    <span class="z">${f.ver!=null&&f.ver>0?"v"+f.ver+" · ":""}${gb(f.size)}</span><button class="cp" data-cp="${esc(D.root.replace(/[\\\/]$/,"")+"\\"+f.path)}">${T("copy")}</button></div>`).join("") + `</div>`;
}

let openId = null;
function openGame(id){
  const g = G.find(x=>x.id===id); if(!g) return;
  openId = id;
  const u = g.upd;
  const updPill = u.have
     ? (u.outdated ? `<div class="pill wa"><div class="k">${T("upd_local")}</div><div class="v">#${u.num ?? "?"}${u.date?" · "+dISO(u.date):""}</div><div class="k" style="margin-top:4px">${T("newer")}: #${u.latestNum} (${dISO(u.latestDate)})</div></div>`
                   : `<div class="pill ok"><div class="k">${T("upd_local")}</div><div class="v">✓ #${u.num ?? "?"} · ${T("latest_l")}</div><div class="k" style="margin-top:4px">${u.date?dISO(u.date):""}</div></div>`)
     : (u.latest ? `<div class="pill no"><div class="k">Update</div><div class="v">${T("not_local")}</div><div class="k" style="margin-top:4px">${T("available")}: #${u.latestNum} (${dISO(u.latestDate)})</div></div>`
                 : `<div class="pill"><div class="k">Update</div><div class="v">${T("not_released")}</div></div>`);
  const basePill = g.base.have ? `<div class="pill ok"><div class="k">${T("base_game")}</div><div class="v">${T("exists")}</div><div class="k" style="margin-top:4px">${g.base.files.map(f=>f.fmt).join(" + ")}</div></div>`
                               : `<div class="pill no"><div class="k">${T("base_game")}</div><div class="v">${T("missing")}</div></div>`;
  const dlcPill = g.dlc.total ? `<div class="pill ${g.dlc.have?"vi":""}"><div class="k">${T("dlc_local")}</div><div class="v">${g.dlc.have} ${T("of")} ${g.dlc.total}</div></div>`
                              : `<div class="pill"><div class="k">DLC</div><div class="v">${T("no_dlc")}</div></div>`;
  const dlcList = g.dlc.items.map(d=>`<div class="dl ${d.have?"":"missing"}"><span class="${d.have?"ok":"mi"}">${d.have?"✓":"○"}</span><span style="flex:1">${esc(d.name)}</span><span class="s" style="color:var(--mut);font-size:12px">${d.id||""}</span></div>`).join("");
  const probs = D.problems.filter(p=>p.game===g.id);
  $("#modal").innerHTML = `
   <div class="hero" style="background-image:url('${esc(g.banner||"")}')"><button class="x" onclick="closeM()">×</button>
     <div class="in">${cover(g,"ic")}<div><h2>${esc(g.name)}</h2><div class="sub">${esc(g.publisher||"")}${g.release?" · "+dYMD(g.release):""}</div>
     <div class="tl" style="position:static;flex-direction:row;flex-wrap:wrap;margin-top:10px">${badges(g)}</div></div></div></div>
   <div class="mb"><div>
     <div class="st3">${basePill}${updPill}${dlcPill}</div>
     ${probs.length?`<div class="sec"><h4>⚠️ ${T("problems")}</h4>${probs.map(p=>`<div class="prob ${p.kind}"><div><div class="m">${esc(pmsg(p))}</div><div class="p">${esc(p.path)}</div></div></div>`).join("")}</div>`:""}
     ${g.desc?`<div class="sec"><h4>${T("desc")}</h4>${g.intro?`<div style="font-weight:700;margin-bottom:8px">${esc(g.intro)}</div>`:""}<div class="desc">${esc(g.desc)}</div></div>`:""}
     ${g.shots.length?`<div class="sec"><h4>Screenshots</h4><div class="shots">${g.shots.map(s=>`<img loading="lazy" src="${esc(s)}" data-lb="${esc(s)}">`).join("")}</div></div>`:""}
     <div class="sec"><h4>📦 ${T("files")}</h4>
       <div style="margin:4px 0 6px;color:var(--mut);font-size:13px">Base</div>${fileRows(g.base.files)}
       <div style="margin:12px 0 6px;color:var(--mut);font-size:13px">Update</div>${fileRows(u.files)}
       <div style="margin:12px 0 6px;color:var(--mut);font-size:13px">DLC</div>${fileRows(g.dlc.items.flatMap(d=>d.files))}
     </div>
   </div><div>
     <div class="sec"><h4>${T("info")}</h4><div class="kv">
       <div>Title ID</div><div style="font-family:var(--mono)">${g.id}</div>
       <div>${T("publisher")}</div><div>${esc(g.publisher||"–")}</div>
       ${g.developer?`<div>Developer</div><div>${esc(g.developer)}</div>`:""}
       <div>${T("release")}</div><div>${dYMD(g.release)}</div>
       <div>${T("players")}</div><div>${g.players||"–"}</div>
       <div>${T("size_local")}</div><div>${gb(g.size)}</div>
       <div>${T("added")}</div><div>${dTS(g.added)}</div>
       ${g.langs.length?`<div>${T("langs")}</div><div>${g.langs.map(esc).join(", ")}</div>`:""}
     </div>${g.cats.length?`<div class="tags" style="margin-top:12px">${g.cats.map(c=>`<span class="tag">${esc(c)}</span>`).join("")}</div>`:""}</div>
     ${g.dlc.total?`<div class="sec"><h4>🧩 DLC · ${g.dlc.have}/${g.dlc.total}</h4>${dlcList}</div>`:""}
     ${u.latest?`<div class="sec"><h4>${T("upd_hist")}</h4><div class="kv"><div>${T("local")}</div><div>${u.have?"#"+(u.num ?? "?")+" (v"+u.ver+")":"—"}</div><div>${T("latest")}</div><div>#${u.latestNum} (v${u.latest}) · ${dISO(u.latestDate)}</div></div></div>`:""}
   </div></div>`;
  $("#ov").classList.add("on"); document.body.style.overflow="hidden";
  $("#modal").querySelectorAll("[data-lb]").forEach(i=>i.onclick=()=>{ $("#lbi").src=i.dataset.lb; $("#lb").classList.add("on"); });
  bindCopy($("#modal"));
  history.replaceState(null,"","#"+g.id);
}
function closeM(){ openId = null; $("#ov").classList.remove("on"); document.body.style.overflow=""; history.replaceState(null,"",location.pathname); }
function toast(t){ const e=$("#toast"); e.textContent=t; e.classList.add("on"); clearTimeout(e._t); e._t=setTimeout(()=>e.classList.remove("on"),1600); }
function bindCopy(root){ root.querySelectorAll("[data-cp]").forEach(b=>b.onclick=ev=>{ ev.stopPropagation(); const t=b.dataset.cp;
  (navigator.clipboard?navigator.clipboard.writeText(t):Promise.reject()).then(()=>toast(T("copied"))).catch(()=>{ prompt(T("path"), t); }); }); }

function renderProblems(){
  const P = D.problems;
  if (!P.length) { $("#pProblems").innerHTML = `<div class="empty">${T("no_prob")}</div>`; return; }
  const groups = ["misplaced","duplicate","oldupd","nobase","unknown"];
  const name = id => (G.find(g=>g.id===id)||{}).name || "";
  $("#pProblems").innerHTML = groups.map(k=>{ const L=P.filter(p=>p.kind===k); if(!L.length) return "";
    return `<h3 style="margin:22px 0 10px">${T("g_"+k)} <span style="color:var(--mut);font-weight:400">(${L.length})</span></h3>` + L.map(p=>`
     <div class="prob ${k}"><div style="flex:1"><div class="m">${p.game?`<span class="g" data-g="${p.game}">${esc(name(p.game))}</span> · `:""}${esc(pmsg(p))}</div><div class="p">${esc(p.path)}</div></div>
     <button class="cp" data-cp="${esc(D.root.replace(/[\\\/]$/,"")+"\\"+p.path)}">${T("copy")}</button></div>`).join(""); }).join("");
  $("#pProblems").querySelectorAll("[data-g]").forEach(e=>e.onclick=()=>openGame(e.dataset.g));
  bindCopy($("#pProblems"));
}

function renderUpdates(){
  const out = G.filter(g=>g.upd.outdated).sort((a,b)=>(b.upd.latestNum-(b.upd.num||0))-(a.upd.latestNum-(a.upd.num||0)) || a.name.localeCompare(b.name,LANG));
  const none = G.filter(g=>!g.upd.have && g.upd.latest && g.base.have).sort((a,b)=>a.name.localeCompare(b.name,LANG));
  const dlc = G.filter(g=>g.dlc.total>g.dlc.have).sort((a,b)=>(b.dlc.total-b.dlc.have)-(a.dlc.total-a.dlc.have) || a.name.localeCompare(b.name,LANG));
  $("#nU").textContent = out.length + none.length;
  const behind = g => { const n = g.upd.latestNum - (g.upd.num||0); return n===1 ? T("u_behind1") : T("u_behind",{n}); };
  const row = (g, mid, right) => `<div class="urow" data-id="${g.id}">${cover(g)}
      <div class="un"><div class="t">${esc(g.name)}</div><div class="s">${esc(g.publisher||"")} · ${g.id}</div></div>
      <div class="um">${mid}</div><div class="ur">${right}</div></div>`;
  let h = `<div class="usum"><div>${T("u_sum",{a:out.length,b:none.length,c:dlc.length})}</div>
     <div class="s">${T("u_check")}: ${D.dbDate?dTS(D.dbDate):"–"}</div></div>`;
  if (!out.length && !none.length) h += `<div class="empty">${T("u_ok")}</div>`;
  if (out.length) h += `<h3 class="uh">${T("u_out")} <span>(${out.length})</span></h3>` + out.map(g=>row(g,
      `<span class="uv old">#${g.upd.num ?? "?"}</span><span class="ua">→</span><span class="uv new">#${g.upd.latestNum}</span>`,
      `<div class="uw">${behind(g)}</div><div class="s">${T("u_have")}: ${g.upd.date?dISO(g.upd.date):"–"} · ${T("u_new")}: ${dISO(g.upd.latestDate)}</div>`)).join("");
  if (none.length) h += `<h3 class="uh">${T("u_none")} <span>(${none.length})</span></h3>` + none.map(g=>row(g,
      `<span class="uv no">—</span><span class="ua">→</span><span class="uv new">#${g.upd.latestNum}</span>`,
      `<div class="s">${T("u_avail")}: #${g.upd.latestNum} · ${dISO(g.upd.latestDate)}</div>`)).join("");
  if (dlc.length) h += `<h3 class="uh">${T("u_dlc")} <span>(${dlc.length})</span></h3>` + dlc.map(g=>{ const miss=g.dlc.items.filter(d=>!d.have);
      return row(g, `<span class="b dlc">DLC ${g.dlc.have}/${g.dlc.total}</span>`,
      `<div class="s ul">${miss.slice(0,3).map(d=>esc(d.name)).join(" · ")}${miss.length>3?` · +${miss.length-3} ${T("u_missing")}`:""}</div>`); }).join("");
  $("#pUpdates").innerHTML = h;
  $("#pUpdates").querySelectorAll("[data-id]").forEach(e=>e.onclick=()=>openGame(e.dataset.id));
}

function tab(t){
  document.querySelectorAll(".tab").forEach(b=>b.classList.toggle("on", b.dataset.tab===t));
  $("#pGames").style.display = t==="games"?"":"none"; $("#pProblems").style.display = t==="problems"?"":"none";
  $("#pUpdates").style.display = t==="updates"?"":"none";
}

function setTheme(m){
  document.documentElement.setAttribute("data-theme", m); localStorageSet("ss_theme", m);
  document.querySelectorAll("#thm button").forEach(b=>b.classList.toggle("on", b.dataset.t===m));
}
function setLang(l){
  LANG = l; localStorageSet("ss_lang", l);
  applyStatic();
  if (D) { renderStats(); renderProblems(); renderUpdates(); draw(); if (openId) openGame(openId); }
}
setTheme(localStorageGet("ss_theme") || "auto");
document.querySelectorAll("#thm button").forEach(b=>b.onclick=()=>{ setTheme(b.dataset.t); toast(T("th_"+b.dataset.t)); });
document.querySelectorAll("#lng button").forEach(b=>b.onclick=()=>setLang(b.dataset.l));

function buildPrint(list, withDlc, withProb){
  const ids = new Set(list.map(g=>g.id));
  const img = g => `<div class="pph" style="position:relative">${esc(initials(g.name))}${(g.icon||g.iconRemote)?`<img style="position:absolute;inset:0" src="${esc(g.icon||g.iconRemote)}" onerror="this.remove()">`:""}</div>`;
  const upd = g => { const u=g.upd;
    if (u.have) return `<span class="${u.outdated?"pa-wa":"pa-ok"}">✓ #${u.num ?? "?"}</span>${u.date?`<div class="pa-s">${dISO(u.date)}</div>`:""}`;
    return u.latest ? `<span class="pa-no">${T("p_no")}</span>` : `<span class="pa-mu">—</span>`; };
  const latest = g => g.upd.latest ? `#${g.upd.latestNum}${g.upd.outdated?' <span class="pa-wa">⚠</span>':(g.upd.have?' <span class="pa-ok">✓</span>':"")}<div class="pa-s">${dISO(g.upd.latestDate)}</div>` : `<span class="pa-mu">—</span>`;
  const dlc = g => g.dlc.total ? `<span class="${g.dlc.have===g.dlc.total?"pa-ok":(g.dlc.have?"pa-wa":"pa-mu")}">${g.dlc.have}/${g.dlc.total}</span>` : `<span class="pa-mu">—</span>`;
  const dlcList = g => (!withDlc || !g.dlc.have) ? "" : `<div class="pa-dl">🧩 ${g.dlc.items.filter(d=>d.have).map(d=>esc(d.name)).join(" · ")}${g.dlc.total>g.dlc.have?` <span class="m">(+${g.dlc.total-g.dlc.have} ${T("p_notown")})</span>`:""}</div>`;
  const tot = list.reduce((a,g)=>a+g.size,0);
  let h = `<div class="pa-h"><div class="jc"><i style="background:#00c3e3"></i><i style="background:#e60012"></i></div>
    <div><h1>${esc(D.app)} · ${T("p_title")}</h1><div class="pa-s">${esc(D.root)}</div></div>
    <div class="d">${T("p_upd")}: ${dTS(D.generated)}<br>${T("p_print")}: ${dTS(Date.now()/1000)}</div></div>
   <div class="pa-st">
    <div><b>${list.length}</b><span>${T("p_games")}${list.length!==G.length?" ("+T("p_from")+" "+G.length+")":""}</span></div>
    <div><b>${list.filter(g=>g.upd.have).length}</b><span>${T("p_withupd")}</span></div>
    <div><b>${list.filter(g=>g.upd.outdated).length}</b><span>${T("p_newer")}</span></div>
    <div><b>${list.filter(g=>g.dlc.have).length}</b><span>${T("p_withdlc")} · ${list.reduce((a,g)=>a+g.dlc.have,0)} DLC</span></div>
    <div><b>${gb(tot)}</b><span>${T("p_size")}</span></div></div>
   <table class="pa-t"><thead><tr><th></th><th>${T("p_game")}</th><th>Base</th><th>${T("upd_local")}</th><th>${T("p_latest")}</th><th>DLC</th><th>${T("p_size")}</th></tr></thead><tbody>`
   + list.map(g=>`<tr><td>${img(g)}</td>
      <td><div class="pa-n">${esc(g.name)}</div><div class="pa-s">${esc(g.publisher||"")}${g.release?" · "+String(g.release).slice(0,4):""} · ${g.id} · ${(g.base.files[0]||g.upd.files[0]||{}).fmt||""}</div>${dlcList(g)}</td>
      <td>${g.base.have?'<span class="pa-ok">✓</span>':'<span class="pa-no">✗</span>'}</td>
      <td>${upd(g)}</td><td>${latest(g)}</td><td>${dlc(g)}</td><td>${gb(g.size)}</td></tr>`).join("")
   + `</tbody></table>`;
  const P = D.problems.filter(p => !p.game || ids.has(p.game));
  if (withProb && P.length) {
    const nm = id => (G.find(g=>g.id===id)||{}).name || "";
    h += `<div class="pa-pb"><h2>⚠ ${T("problems")} (${P.length})</h2>` + P.map(p=>`<div class="pa-pr"><b>${T("k_"+p.kind)}</b>${p.game?" · "+esc(nm(p.game)):""} — ${esc(pmsg(p))}<div class="p">${esc(p.path)}</div></div>`).join("") + `</div>`;
  }
  h += `<div class="pa-f">${esc(D.app)} v${esc(D.version)} · Developer: ${esc(D.credit)} · ${esc(D.team)}</div>`;
  $("#printArea").innerHTML = h;
}
function doPdf(mode){
  $("#pdfMenu").classList.remove("on");
  const list = mode==="view" ? filtered() : [...G].sort((a,b)=>a.name.localeCompare(b.name,LANG));
  buildPrint(list, $("#pdfDlc").checked, $("#pdfProb").checked);
  const imgs = [...$("#printArea").querySelectorAll("img")];
  toast(T("pdf_wait"));
  Promise.race([Promise.all(imgs.map(i=>i.complete?1:new Promise(r=>{i.onload=i.onerror=r}))), new Promise(r=>setTimeout(r,6000))])
    .then(()=>setTimeout(()=>window.print(),150));
}

applyStatic();
if (D) {
  renderStats(); renderProblems(); renderUpdates(); draw();
  document.querySelectorAll(".tab").forEach(b=>b.onclick=()=>tab(b.dataset.tab));
  let to; $("#q").oninput = e => { clearTimeout(to); to=setTimeout(()=>{ st.q=e.target.value; draw(); }, 120); };
  $("#sort").onchange = e => { st.sort=e.target.value; draw(); };
  $("#vGrid").onclick = () => { st.view="grid"; localStorageSet("ss_view","grid"); draw(); };
  $("#vList").onclick = () => { st.view="list"; localStorageSet("ss_view","list"); draw(); };
  $("#ov").onclick = e => { if(e.target.id==="ov") closeM(); };
  $("#lb").onclick = () => $("#lb").classList.remove("on");
  document.addEventListener("keydown", e => {
    if (e.key==="Escape") { if($("#lb").classList.contains("on")) $("#lb").classList.remove("on"); else closeM(); }
    if (e.key==="/" && document.activeElement!==$("#q")) { e.preventDefault(); $("#q").focus(); }
  });
  $("#pdfBtn").onclick = e => { e.stopPropagation(); $("#pdfN").textContent = "("+filtered().length+")"; $("#pdfMenu").classList.toggle("on"); };
  $("#pdfMenu").onclick = e => e.stopPropagation();
  document.addEventListener("click", () => $("#pdfMenu").classList.remove("on"));
  $("#pdfMenu").querySelectorAll("[data-pdf]").forEach(b => b.onclick = () => doPdf(b.dataset.pdf));
  const prefs = localStorageGet("ss_pdf"); if (prefs) { const [a,b]=prefs.split(","); $("#pdfDlc").checked=a==="1"; $("#pdfProb").checked=b==="1"; }
  ["#pdfDlc","#pdfProb"].forEach(s=>$(s).onchange=()=>localStorageSet("ss_pdf",($("#pdfDlc").checked?1:0)+","+($("#pdfProb").checked?1:0)));
  const qs = new URLSearchParams(location.search);
  if (qs.get("lang") && I18N[qs.get("lang")]) setLang(qs.get("lang"));
  if (qs.has("pdf")) setTimeout(()=>doPdf("all"), 400);
  else if (location.hash.length>1) openGame(location.hash.slice(1));
}
</script>
</body>
</html>
"""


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

        def quit_app(self):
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
    if "--scan" in sys.argv:
        i = sys.argv.index("--scan")
        s = load_settings()
        set_lang(s.get("lang") or "")
        if "--lang" in sys.argv:
            set_lang(sys.argv[sys.argv.index("--lang") + 1])
        if len(sys.argv) > i + 1 and not sys.argv[i + 1].startswith("--"):
            s["root"] = sys.argv[i + 1]
        if "--out" in sys.argv:
            s["out_dir"] = sys.argv[sys.argv.index("--out") + 1]
        Scanner(s).run()
    else:
        run_gui(start_in_tray="--tray" in sys.argv)
