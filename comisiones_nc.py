import csv
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path


ARCHIVO_TARIFAS = Path(__file__).resolve().parent / "config" / "comisiones_nc.csv"
CENTAVO = Decimal("0.01")
CIEN = Decimal("100")


def calcular_comisiones(valor_nominal):
    """Devuelve cargos estimados sobre el nominal, o None si falta el tramo."""
    nominal = Decimal(str(valor_nominal))
    if not nominal.is_finite() or nominal <= 0:
        raise ValueError("El valor nominal debe ser positivo y finito.")

    with ARCHIVO_TARIFAS.open(encoding="utf-8-sig", newline="") as archivo:
        for fila in csv.DictReader(archivo, delimiter=";"):
            desde = Decimal(fila["desde_usd"])
            hasta = Decimal(fila["hasta_usd"])

            if desde <= nominal <= hasta:
                tasa_casa = Decimal(fila["comision_casa_pct"])
                tasa_bolsa = Decimal(fila["comision_bolsa_pct"])
                minimo = Decimal(fila["minimo_usd"].strip() or "0")

                casa = max(nominal * tasa_casa / CIEN, minimo)
                bolsa = nominal * tasa_bolsa / CIEN

                casa = casa.quantize(CENTAVO, rounding=ROUND_HALF_UP)
                bolsa = bolsa.quantize(CENTAVO, rounding=ROUND_HALF_UP)

                return {"casa": casa, "bolsa": bolsa, "total": casa + bolsa}

    return None


if __name__ == "__main__":
    for monto in (800, 1000, 3000, 5001):
        cargos = calcular_comisiones(monto)

        if cargos is None:
            print(f"USD {monto}: sin tarifa definida")
        else:
            print(f"USD {monto}: casa {cargos['casa']:.2f} + "
                  f"bolsa {cargos['bolsa']:.2f} = USD {cargos['total']:.2f}")