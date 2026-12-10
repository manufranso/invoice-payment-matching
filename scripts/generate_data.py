"""Genera datos sinteticos de facturas y extracto bancario para probar la conciliacion.

Crea tres archivos en la carpeta de salida (por defecto data/):
- invoices.csv: facturas emitidas
- bank_statement.csv: movimientos del banco
- expected_matches.csv: la solucion correcta de cada movimiento (para medir el acierto)

Uso:
    python scripts/generate_data.py                       # datos oficiales (seed 42)
    python scripts/generate_data.py --seed 7 --out output/seed_7
"""
import argparse
import random
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
from faker import Faker

# --- 1. Configuracion -------------------------------------------------------
parser = argparse.ArgumentParser(description="Genera facturas y extracto sinteticos")
parser.add_argument("--seed", type=int, default=42)
parser.add_argument("--out", default="data", help="carpeta de salida")
args = parser.parse_args()

SEED = args.seed     # misma semilla = mismos datos cada vez que se ejecuta
N_CUSTOMERS = 30
N_INVOICES = 120
VAT = 0.21           # IVA
START = date(2026, 9, 1)
DATA_DIR = Path(__file__).resolve().parent.parent / args.out

random.seed(SEED)
Faker.seed(SEED)
fake = Faker("es_ES")

# --- 2. Clientes y facturas -------------------------------------------------
customers = [{"customer": fake.company(), "cif": fake.cif()} for _ in range(N_CUSTOMERS)]

invoices = []
for i in range(1, N_INVOICES + 1):
    c = random.choice(customers)
    issue = START + timedelta(days=random.randint(0, 90))
    base = round(random.uniform(100, 5000), 2)
    invoices.append({
        "invoice_number": f"2026-{i:04d}",
        "customer": c["customer"],
        "cif": c["cif"],
        "issue_date": issue,
        "due_date": issue + timedelta(days=30),
        "amount": round(base * (1 + VAT), 2),
    })

# --- 3. Movimientos del banco, con los casos dificiles ----------------------
movements = []   # lo que ve el banco
expected = []    # la respuesta correcta (solo para evaluar, el motor no la ve)


def add_movement(when, concept, amount, invoice_numbers, case):
    movement_id = f"M{len(movements) + 1:04d}"
    movements.append({"movement_id": movement_id, "date": when,
                      "concept": concept, "amount": round(amount, 2)})
    expected.append({"movement_id": movement_id,
                     "invoice_numbers": ";".join(invoice_numbers), "case": case})


def payment_date(inv):
    return inv["issue_date"] + timedelta(days=random.randint(5, 45))


def short_name(name):
    return name.upper().replace(",", "").replace(".", "")[:20]


pending = invoices.copy()
random.shuffle(pending)

while pending:
    inv = pending.pop()
    name, num, r = short_name(inv["customer"]), inv["invoice_number"], random.random()

    if r < 0.50:    # exacto
        add_movement(payment_date(inv), f"TRANSF {name} FRA {num}", inv["amount"], [num], "exact")
    elif r < 0.62:  # referencia mal escrita
        typo = random.choice([f"FACT {num.replace('-', '')}", f"F.{int(num[-4:])}", f"FRA{num[-4:]}"])
        add_movement(payment_date(inv), f"TRF {name} {typo}", inv["amount"], [num], "reference_typo")
    elif r < 0.68:  # pago parcial
        add_movement(payment_date(inv), f"TRANSF {name} FRA {num}",
                     inv["amount"] * random.choice([0.3, 0.5]), [num], "partial")
    elif r < 0.74:  # comision bancaria descontada
        add_movement(payment_date(inv), f"TRANSF {name} FRA {num}",
                     inv["amount"] - random.uniform(1.5, 3.5), [num], "bank_fee")
    elif r < 0.88:  # pago agrupado: dos facturas del mismo cliente en un cobro
        other = next((p for p in pending if p["customer"] == inv["customer"]), None)
        if other:
            pending.remove(other)
            add_movement(payment_date(other), f"TRANSF {name} FRAS {num} {other['invoice_number']}",
                         inv["amount"] + other["amount"], [num, other["invoice_number"]], "grouped")
        else:
            add_movement(payment_date(inv), f"TRANSF {name} FRA {num}", inv["amount"], [num], "exact")
    # el resto: factura sin cobrar (no genera movimiento)

for m in random.sample(movements, 3):   # duplicados
    add_movement(m["date"], m["concept"], m["amount"], [], "duplicate")

for _ in range(5):                       # cobros que no son de ninguna factura
    add_movement(START + timedelta(days=random.randint(0, 120)),
                 f"TRANSF {short_name(fake.company())}", random.uniform(50, 3000), [], "unknown")

# --- 4. Guardar -------------------------------------------------------------
DATA_DIR.mkdir(parents=True, exist_ok=True)
pd.DataFrame(invoices).to_csv(DATA_DIR / "invoices.csv", index=False)
pd.DataFrame(movements).sort_values("date").to_csv(DATA_DIR / "bank_statement.csv", index=False)
expected_df = pd.DataFrame(expected)
expected_df.to_csv(DATA_DIR / "expected_matches.csv", index=False)

print(f"[seed {SEED}] Facturas: {len(invoices)} | Movimientos: {len(movements)}")
print(expected_df["case"].value_counts().to_string())