"""Genera el informe Excel de conciliacion en output/."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from matching.engine import load_data, reconcile  # noqa: E402
from matching.report import write_report  # noqa: E402

invoices, statement = load_data(ROOT / "data")
result = reconcile(statement, invoices)
path = ROOT / "output" / "reconciliation_report.xlsx"
write_report(path, result, statement, invoices)
print(f"Informe creado: {path}")