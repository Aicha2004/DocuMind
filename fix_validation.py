from pathlib import Path
from datetime import datetime

path = Path("ai_engine.py")
original = path.read_text(encoding="utf-8")

old = '''if Decimal(parsed) == Decimal(value):'''
new = '''if Decimal(parsed) == Decimal(str(value).replace(",", "").strip()):'''

if old not in original:
    raise SystemExit("STOP: Expected code not found. No changes made.")

backup = path.with_name(
    "ai_engine_backup_" + datetime.now().strftime("%Y%m%d_%H%M%S") + ".py"
)
backup.write_text(original, encoding="utf-8")

path.write_text(original.replace(old, new, 1), encoding="utf-8")
print("Backup:", backup)
print("Monetary validation updated.")
