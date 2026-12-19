<div align="center">

# 🎮 SwitchShelf

**Όμορφος κατάλογος HTML5 για τα Nintendo Switch backups σου. Βλέπεις με μια ματιά τι έχεις: Base, Update, DLC.**

[![Version](https://img.shields.io/github/v/release/nikkpap/SwitchShelf?label=έκδοση&color=e60012)](../../releases/latest)
![Platform](https://img.shields.io/badge/platform-Windows-00c3e3)
![Python](https://img.shields.io/badge/python-3.10%2B-3776ab)
![Languages](https://img.shields.io/badge/UI-English%20%7C%20Ελληνικά-9b7bff)

[English](README.md) · **Ελληνικά**

<img src="docs/screenshots/catalog-dark.png" alt="Ο κατάλογος SwitchShelf, σκοτεινό θέμα" width="100%">

</div>

> Όλοι οι τίτλοι, οι εκδότες και τα covers στα screenshots είναι **φανταστικά δεδομένα επίδειξης** που φτιάχτηκαν για αυτό το README.

---

## ✨ Δυνατότητες

| | |
|---|---|
| 🔍 **Ακριβής αναγνώριση** | Διαβάζει το Title ID, τον τύπο (Base / Update / DLC) και την ακριβή έκδοση **μέσα από κάθε NSP/NSZ** (`cnmt.xml` / ticket). Το όνομα του αρχείου δεν παίζει ρόλο. Τα XCI χωρίς ID ταιριάζονται με το όνομα. |
| ⬆️ **Update** | Δείχνει ποιο update έχεις τοπικά (#αριθμός + ημερομηνία) και σε ειδοποιεί ⚠️ όταν υπάρχει νεότερο. Η καρτέλα **Updates** συγκεντρώνει όσα έχουν μείνει πίσω. Η λίστα ανανεώνεται κάθε μέρα. |
| 🧩 **DLC** | Πόσα έχεις από όσα υπάρχουν (`DLC 3/5`), με λίστα ✓ / ○. |
| ⚠️ **Προβλήματα** | Αρχεία σε λάθος φάκελο, διπλά, παλιά updates που περισσεύουν, Update/DLC χωρίς Base, άγνωστα αρχεία. |
| 👁 **Αυτόματη παρακολούθηση** | Ρίχνεις νέο παιχνίδι στον φάκελο και ο κατάλογος ενημερώνεται μόνος του μόλις τελειώσει η αντιγραφή, με ειδοποίηση στο tray. |
| 🌗 **Θέματα** | Αυτόματο / Φωτεινό / Σκοτεινό. Ο browser θυμάται την επιλογή. |
| 🌍 **Γλώσσες** | Ελληνικά και English, και στην εφαρμογή και στο site. |
| 📄 **Εξαγωγή PDF** | Όλος ο κατάλογος ή μόνο όσα φαίνονται με τα φίλτρα, με λίστες DLC και σελίδα προβλημάτων. |
| ⭐ **Κατάλογος RomSlab** | Ξεχωριστή σελίδα με όλο τον κατάλογο της RomSlab (10k+ παιχνίδια), εξώφυλλα/στοιχεία από titledb, φίλτρα κονσόλας (NSP, XCI, NSZ, Switch 2, PS5, PC, Xbox…), λίστα επιθυμιών ⭐, καθολική αναζήτηση και **Fav group** που εξάγει τα links λήψης των επιλεγμένων παιχνιδιών σε αρχείο `.txt`. |
| ☁️ **Live στο GitHub Pages** | Κάθε scan μπορεί να δημοσιεύει το site στο GitHub Pages με τη βιβλιοθήκη κρυπτογραφημένη στο `library.enc.json` (PBKDF2-SHA256 + AES-256-GCM). Η live σελίδα το ξεκλειδώνει στον browser με τον κωδικό sync. |
| 📱 **Responsive** | Υπολογιστής, tablet, κινητό. Βάλ' το στο NAS και δες το από τον καναπέ. |
| 🚀 **Χωρίς ρυθμίσεις** | Εγκαθιστά μόνο του ό,τι χρειάζεται. Μπορεί να ξεκινά με τα Windows και να μένει στο tray. |

Τα στοιχεία των τίτλων έρχονται από το δωρεάν [titledb](https://github.com/blawar/titledb) και ανανεώνονται αυτόματα κάθε 7 μέρες.

## 📸 Screenshots

<table>
<tr>
<td width="50%"><img src="docs/screenshots/catalog-light.png" alt="Φωτεινό θέμα"><br><sub>Φωτεινό θέμα</sub></td>
<td width="50%"><img src="docs/screenshots/game-el.png" alt="Σελίδα παιχνιδιού"><br><sub>Σελίδα παιχνιδιού: κατάσταση Base / Update / DLC, προβλήματα, αρχεία</sub></td>
</tr>
<tr>
<td><img src="docs/screenshots/problems-dark.png" alt="Προβλήματα"><br><sub>Προβλήματα: λάθος φάκελος, διπλά, παλιά updates…</sub></td>
<td><img src="docs/screenshots/updates-el.png" alt="Καρτέλα Updates" width="60%"><br><sub>Καρτέλα Updates: τι έχει μείνει πίσω και πόσο</sub></td>
</tr>
<tr>
<td><img src="docs/screenshots/pdf-menu.png" alt="Μενού PDF"><br><sub>Εξαγωγή PDF με ένα κλικ</sub></td>
<td><img src="docs/screenshots/pdf-page.png" alt="Σελίδα PDF" width="70%"><br><sub>Κατάλογος A4 για εκτύπωση (<a href="docs/sample-catalog.pdf">δείγμα PDF</a>)</sub></td>
</tr>
<tr>
<td><img src="docs/screenshots/app-el.png" alt="Εφαρμογή"><br><sub>Η εφαρμογή: σάρωση, αυτόματη παρακολούθηση, tray</sub></td>
<td><img src="docs/screenshots/game-dark.png" alt="Αγγλικά"><br><sub>Αγγλικό περιβάλλον</sub></td>
</tr>
</table>

<p align="center">
<img src="docs/screenshots/mobile-light-el.png" width="24%" alt="Κινητό, φωτεινό">
<img src="docs/screenshots/mobile-grid.png" width="24%" alt="Κινητό, πλέγμα">
<img src="docs/screenshots/mobile-game.png" width="24%" alt="Κινητό, παιχνίδι">
</p>

## 🚀 Εγκατάσταση (για αρχάριους)

1. Εγκατέστησε **Python 3.10+** για Windows από το [python.org](https://www.python.org/downloads/) και τσέκαρε **«Add Python to PATH»**.
2. Κατέβασε το `SwitchShelf_vX.Y.Z.pyw` από τα [**Releases**](../../releases/latest).
3. Κάνε διπλό κλικ. Την πρώτη φορά εγκαθιστά **μόνο του** ό,τι χρειάζεται (PyQt6).
4. Διάλεξε τον φάκελο με τα παιχνίδια (π.χ. `Z:\`), πάτα **🔄 Scan τώρα** και μετά **🌐 Άνοιγμα καταλόγου**.

> Η πρώτη σάρωση κατεβάζει τη βάση τίτλων (~180 MB) και τα covers, οπότε παίρνει λίγα λεπτά. Οι επόμενες σαρώσεις κρατάνε δευτερόλεπτα.

Ο κατάλογος γράφεται στο `<φάκελος παιχνιδιών>\_SwitchShelf\` (`index.html`, `romslab.html`, `data.js`, `romslab-data.js`, `img\`). Ανοίγει σε οποιονδήποτε browser, ή μπορείς να τον σερβίρεις από το NAS (π.χ. Synology Web Station).

### 🌐 Live (GitHub Pages)

**Live:** https://nikkpap.github.io/SwitchShelf/ · Σελίδα RomSlab: https://nikkpap.github.io/SwitchShelf/romslab.html

Η τοπική εφαρμογή και ο τοπικός server (`out_dir`, bridge στο `127.0.0.1`) μένουν ίδιοι. Αν το `sync_dir` δείχνει στο `site/` ενός clone του repo και έχει οριστεί `sync_key` στο `%LOCALAPPDATA%\SwitchShelf\settings.json`, κάθε scan γράφει το `site/library.enc.json` (κρυπτογραφημένο με τον κωδικό sync) μαζί με τις δημόσιες σελίδες και κάνει commit/push στο GitHub. Στο GitHub Pages το `data.js` είναι μόνο stub, οπότε οι σελίδες κατεβάζουν και ξεκλειδώνουν το `library.enc.json` στον browser (WebCrypto). Ο κωδικός sync δεν μπαίνει ποτέ στο repo.

## 📁 Δομή φακέλου (προτεινόμενη, όχι υποχρεωτική)

```
Z:\
├── 1.BASE\
├── 2.UPDATE\
└── 3.DLC\<όνομα παιχνιδιού>\
```

Αν οι φάκελοι έχουν στο όνομα `BASE` / `UPDATE` / `DLC`, το SwitchShelf σε ειδοποιεί όταν ένα αρχείο είναι σε λάθος φάκελο. Οι φάκελοι που ξεκινούν με `_` ή `.` αγνοούνται.

## ⌨️ Γραμμή εντολών

```bat
python  SwitchShelf_v1.3.9.pyw --scan Z:\                 :: σάρωση χωρίς παράθυρο (π.χ. Task Scheduler)
python  SwitchShelf_v1.3.9.pyw --scan Z:\ --out D:\site   :: άλλος φάκελος εξόδου
python  SwitchShelf_v1.3.9.pyw --scan Z:\ --lang el       :: επιλογή γλώσσας (el / en)
python  SwitchShelf_v1.3.9.pyw --scan Z:\ --sync-dir DIR --sync-key KEY   :: σάρωση + sync στο GitHub
python  SwitchShelf_v1.3.9.pyw --sync-only               :: νέο sync χωρίς σάρωση
pythonw SwitchShelf_v1.3.9.pyw --tray                     :: εκκίνηση κρυφά στο tray
```

## 🛠 Ανάπτυξη

- `src/app.py`: σάρωση, βάση τίτλων, εφαρμογή PyQt6
- `src/template.html`: το τοπικό site του καταλόγου
- `src/romslab_template.html`: το site του καταλόγου RomSlab
- `.github/workflows/pages.yml` + `site/`: δημοσίευση στο GitHub Pages
- `python build.py`: χτίζει το `SwitchShelf_v<έκδοση>.pyw` (η έκδοση διαβάζεται από το `APP_VERSION`)

## 📝 Αλλαγές

- **1.3.9**: Ξεχωριστή σελίδα **RomSlab** (sync, φίλτρα κονσόλας NSP/XCI/NSZ/Switch 2/PS5/PC/Xbox, λίστα επιθυμιών ⭐, καθολική αναζήτηση), κρυπτογραφημένο sync στο GitHub Pages (`library.enc.json`, PBKDF2-SHA256 + AES-256-GCM, ξεκλείδωμα στον browser), CORS στο τοπικό bridge για `https://*.github.io`.
- **1.2.0**: Νέα καρτέλα ⬆️ **Updates** με όλα τα παιχνίδια που έχουν νεότερο update, κανένα update ή DLC που λείπουν. Η λίστα updates ανανεώνεται **κάθε μέρα**.
- **1.1.0**: Ελληνικά / Αγγλικά σε εφαρμογή και site. Η σελίδα παιχνιδιού προσαρμόζεται πλήρως (δεν κόβεται πια). Νέα κεφαλίδα για κινητό.
- **1.0.2**: Θέμα Αυτόματο / Φωτεινό / Σκοτεινό, νέα παλέτα, γραμματοσειρές Inter + JetBrains Mono.
- **1.0.1**: 📄 Εξαγωγή PDF (όλα ή φιλτραρισμένα, με DLC και προβλήματα).
- **1.0.0**: Πρώτη έκδοση.

## ⚖️ Αποποίηση

Το SwitchShelf **δεν περιέχει, δεν κατεβάζει και δεν μοιράζεται παιχνίδια**. Απλώς καταγράφει αρχεία που ήδη έχεις στον δικό σου αποθηκευτικό χώρο. Το Nintendo Switch είναι εμπορικό σήμα της Nintendo. Το project δεν σχετίζεται με τη Nintendo ούτε έχει την έγκρισή της. Τα covers και οι περιγραφές στον κατάλογο κατεβαίνουν από δημόσια μεταδεδομένα την ώρα που τρέχει η εφαρμογή και δεν διανέμονται μαζί με το project.

---

<div align="center">

Δημιουργός: **Nikolaos K. Paridis (aka nikkpap)** · ALU DEV TEAM

</div>
