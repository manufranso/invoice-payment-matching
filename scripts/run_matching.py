"""Ejecuta la conciliacion y la compara con la hoja de respuestas.

Uso:
    python scripts/run_matching.py                      # datos oficiales (data/)
    python scripts/run_matching.py --data output/seed_7
"""
import argparse
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from matching.engine import load_data, reconcile  # noqa: E402

parser = argparse.ArgumentParser(description="Concilia y evalua contra la hoja de respuestas")
parser.add_argument("--data", default="data", help="carpeta con los CSV")
args = parser.parse_args()
DATA = ROOT / args.data

invoices, statement = load_data(DATA)
result = reconcile(statement, invoices)

# --- Evaluacion contra la hoja de respuestas -------------------------------
expected = pd.read_csv(DATA / "expected_matches.csv").fillna("")
merged = expected.merge(result, on="movement_id", how="left", suffixes=("_expected", "_found"))
merged["invoice_numbers_found"] = merged["invoice_numbers_found"].fillna("")
merged["correct"] = merged["invoice_numbers_expected"] == merged["invoice_numbers_found"]
merged["proposed"] = merged["invoice_numbers_found"] != ""

summary = merged.groupby("case").agg(
    total=("movement_id", "count"),
    proposed=("proposed", "sum"),
    correct=("correct", "sum"),
)
print(f"\n=== {args.data} ===")
print(summary.to_string())
print(f"Acierto global: {merged['correct'].mean():.1%}")