"""Construye las hojas del informe de conciliacion."""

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