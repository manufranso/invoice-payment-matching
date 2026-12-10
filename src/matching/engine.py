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

MAX_FEE = 5.0  # comision bancaria maxima que aceptamos, en euros


def match_bank_fee(statement, invoices):
    """Regla 2: referencia correcta y llegan unos euros menos (comision del banco)."""
    amounts = invoices.set_index("invoice_number")["amount"]
    matches = []
    for row in statement.itertuples():
        refs = [r for r in find_invoice_refs(row.concept) if r in amounts.index]
        if len(refs) != 1:
            continue
        fee = round(amounts[refs[0]] - row.amount, 2)
        if 0 < fee <= MAX_FEE:
            matches.append({"movement_id": row.movement_id,
                            "invoice_numbers": refs[0],
                            "rule": "bank_fee",
                            "fee": fee})
    return pd.DataFrame(matches, columns=["movement_id", "invoice_numbers", "rule", "fee"])

def match_grouped(statement, invoices):
    """Regla 3: un cobro que paga varias facturas a la vez (importe = suma)."""
    amounts = invoices.set_index("invoice_number")["amount"]
    matches = []
    for row in statement.itertuples():
        refs = [r for r in find_invoice_refs(row.concept) if r in amounts.index]
        if len(refs) < 2:
            continue
        if abs(amounts[refs].sum() - row.amount) < TOLERANCE:
            matches.append({"movement_id": row.movement_id,
                            "invoice_numbers": ";".join(refs),
                            "rule": "grouped"})
    return pd.DataFrame(matches, columns=["movement_id", "invoice_numbers", "rule"])

def match_partial(statement, invoices):
    """Regla 4: referencia correcta pero paga solo una parte de la factura."""
    amounts = invoices.set_index("invoice_number")["amount"]
    matches = []
    for row in statement.itertuples():
        refs = [r for r in find_invoice_refs(row.concept) if r in amounts.index]
        if len(refs) != 1:
            continue
        pending_amount = round(amounts[refs[0]] - row.amount, 2)
        if pending_amount > MAX_FEE and row.amount > 0:
            matches.append({"movement_id": row.movement_id,
                            "invoice_numbers": refs[0],
                            "rule": "partial",
                            "pending_amount": pending_amount})
    return pd.DataFrame(matches, columns=["movement_id", "invoice_numbers", "rule", "pending_amount"])    


def find_duplicates(statement):
    """Regla 0: mismo dia, concepto e importe que un movimiento anterior."""
    ordered = statement.sort_values("movement_id")
    is_dup = ordered.duplicated(subset=["date", "concept", "amount"], keep="first")
    return set(ordered.loc[is_dup, "movement_id"])


RULES = [match_exact, match_bank_fee, match_grouped, match_partial]


def reconcile(statement, invoices):
    """Aplica las reglas en orden; cada una solo ve lo que las anteriores no resolvieron."""
    duplicates = find_duplicates(statement)
    pending = statement[~statement["movement_id"].isin(duplicates)]

    results = [pd.DataFrame({"movement_id": sorted(duplicates),
                             "invoice_numbers": "", "rule": "duplicate"})]
    for rule in RULES:
        found = rule(pending, invoices)
        results.append(found)
        pending = pending[~pending["movement_id"].isin(found["movement_id"])]
    return pd.concat(results, ignore_index=True)