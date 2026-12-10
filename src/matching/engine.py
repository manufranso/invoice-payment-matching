"""Motor de conciliacion: empareja movimientos del banco con facturas."""
import re

import pandas as pd

# Numero de factura bien escrito: 2026-0045
INVOICE_PATTERN = REF_PATTERNS = [
    re.compile(r"\b2026-?(\d{4})\b"),       # 2026-0045 o 20260045
    re.compile(r"\bF\.(\d{1,4})\b"),        # F.45
    re.compile(r"\bFRA(\d{4})\b"),          # FRA0045
]
TOLERANCE = 0.01  # diferencia maxima en euros para considerar dos importes iguales


def load_data(data_dir):
    invoices = pd.read_csv(data_dir / "invoices.csv", parse_dates=["issue_date", "due_date"])
    statement = pd.read_csv(data_dir / "bank_statement.csv", parse_dates=["date"])
    return invoices, statement


def find_invoice_refs(concept):
    """Devuelve los numeros de factura del concepto, normalizados a 2026-NNNN."""
    refs = []
    for pattern in REF_PATTERNS:
        for number in pattern.findall(concept):
            ref = f"2026-{int(number):04d}"
            if ref not in refs:
                refs.append(ref)
    return refs


def match_exact(statement, invoices):
    """Regla 1: referencia correcta en el concepto e importe identico."""
    amounts = invoices.set_index("invoice_number")["amount"]
    matches = []
    for row in statement.itertuples():
        refs = [r for r in find_invoice_refs(row.concept) if r in amounts.index]
        if len(refs) == 1 and abs(amounts[refs[0]] - row.amount) < TOLERANCE:
            matches.append({"movement_id": row.movement_id,
                            "invoice_numbers": refs[0],
                            "rule": "exact"})
    return pd.DataFrame(matches, columns=["movement_id", "invoice_numbers", "rule"])


def find_duplicates(statement):
    """Regla 0: mismo dia, concepto e importe que un movimiento anterior."""
    ordered = statement.sort_values("movement_id")
    is_dup = ordered.duplicated(subset=["date", "concept", "amount"], keep="first")
    return set(ordered.loc[is_dup, "movement_id"])


def reconcile(statement, invoices):
    """Aplica las reglas en orden y devuelve una fila por movimiento resuelto."""
    duplicates = find_duplicates(statement)
    clean = statement[~statement["movement_id"].isin(duplicates)]

    results = [
        pd.DataFrame({"movement_id": sorted(duplicates),
                      "invoice_numbers": "", "rule": "duplicate"}),
        match_exact(clean, invoices),
    ]
    return pd.concat(results, ignore_index=True)