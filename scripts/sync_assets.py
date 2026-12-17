from pathlib import Path
from shutil import copytree
root = Path(__file__).resolve().parent.parent
for d in ("css", "js", "images"):
    copytree(root / "static" / d, root / "public" / "static" / d, dirs_exist_ok=True)
