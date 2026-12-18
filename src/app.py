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


HTML_TEMPLATE = r"""@@HTML@@"""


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
