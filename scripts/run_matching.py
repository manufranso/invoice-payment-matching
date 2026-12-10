"""Ejecuta la conciliacion y la compara con la hoja de respuestas."""
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from matching.engine import load_data, match_exact  # noqa: E402

invoices, statement = load_data(ROOT / "data")
result = match_exact(statement, invoices)

# --- Evaluacion contra la hoja de respuestas -------------------------------
expected = pd.read_csv(ROOT / "data" / "expected_matches.csv").fillna("")
merged = expected.merge(result, on="movement_id", how="left", suffixes=("_expected", "_found"))
merged["invoice_numbers_found"] = merged["invoice_numbers_found"].fillna("")
merged["correct"] = merged["invoice_numbers_expected"] == merged["invoice_numbers_found"]
merged["proposed"] = merged["invoice_numbers_found"] != ""

summary = merged.groupby("case").agg(
    total=("movement_id", "count"),
    proposed=("proposed", "sum"),
    correct=("correct", "sum"),
)
print(summary.to_string())
print(f"\nAcierto global: {merged['correct'].mean():.1%}")