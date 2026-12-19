"""?????? ?? SwitchShelf_vX.Y.Z.pyw ??? src/app.py + src/template.html + src/romslab_template.html"""
import re, pathlib
root = pathlib.Path(__file__).parent
app = (root / "src/app.py").read_text(encoding="utf-8")
html = (root / "src/template.html").read_text(encoding="utf-8")
rlhtml = (root / "src/romslab_template.html").read_text(encoding="utf-8")
ver = re.search(r'APP_VERSION = "([\d.]+)"', app).group(1)
for old in root.glob("SwitchShelf_v*.pyw"):
    old.unlink()
out = root / f"SwitchShelf_v{ver}.pyw"
out.write_text(app.replace("@@HTML@@", html).replace("@@ROMSLAB_HTML@@", rlhtml), encoding="utf-8")
print("?", out.name)
