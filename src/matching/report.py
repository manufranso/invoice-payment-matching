"""Construye las hojas del informe de conciliacion."""

import pandas as pd
MATCHED_RULES = ["exact", "bank_fee", "grouped", "partial"]


def build_matched(result, statement, invoices):
    """Hoja de conciliados: movimientos asignados a una o varias facturas."""
    matched = result[result["rule"].isin(MATCHED_RULES)]
    matched = matched.merge(statement, on="movement_id", how="left")

    customers = invoices.set_index("invoice_number")["customer"]
    first_invoice = matched["invoice_numbers"].str.split(";").str[0]
    matched["customer"] = first_invoice.map(customers)

    columns = ["movement_id", "date", "customer", "concept", "amount",
               "invoice_numbers", "rule", "fee", "pending_amount"]
    return matched[columns].sort_values("movement_id")

def build_pending(result, invoices):
    """Hoja de pendientes: facturas sin ningun cobro y saldos de pagos parciales."""
    matched = result[result["rule"].isin(MATCHED_RULES)]
    collected = matched["invoice_numbers"].str.split(";").explode()

    unpaid = invoices[~invoices["invoice_number"].isin(collected)].copy()
    unpaid["pending_amount"] = unpaid["amount"]
    unpaid["status"] = "sin pagar"

    partial = result[result["rule"] == "partial"][["invoice_numbers", "pending_amount"]]
    partial = partial.merge(invoices, left_on="invoice_numbers", right_on="invoice_number")
    partial["status"] = "parcial"

    columns = ["invoice_number", "customer", "due_date", "amount", "pending_amount", "status"]
    pending = pd.concat([unpaid[columns], partial[columns]])
    return pending.sort_values("due_date")

def build_review(result, statement):
    """Hoja de revision: duplicados y movimientos que no sabemos asignar."""
    review = statement.merge(result[["movement_id", "rule"]], on="movement_id", how="left")
    review = review[~review["rule"].isin(MATCHED_RULES)].copy()

    review["reason"] = review["rule"].map({"duplicate": "posible duplicado"})
    review["reason"] = review["reason"].fillna("sin identificar")

    columns = ["movement_id", "date", "concept", "amount", "reason"]
    return review[columns].sort_values("movement_id")