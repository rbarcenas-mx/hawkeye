"""Verify a deal against the live Liverpool PDP.

Usage:
    PYTHONPATH=src xvfb-run -a .venv/bin/python scripts/verify_deal.py 1194987966
    PYTHONPATH=src xvfb-run -a .venv/bin/python scripts/verify_deal.py <product_id_or_sku>

Prints the PDP's current price, official reference price, and the discount
Liverpool itself advertises, so you can compare against the price Hawkeye
captured and against other stores.
"""

import asyncio
import sys

from hawkeye.adapters.liverpool.client import LiverpoolAdapter
from hawkeye.adapters.sql.database import SessionLocal
from hawkeye.adapters.sql.models import PriceSnapshotORM, ProductORM


def resolve_sku(arg: str) -> str:
    if arg.isdigit() and len(arg) <= 6:
        with SessionLocal() as session:
            product = session.get(ProductORM, int(arg))
            if product is not None:
                return product.external_id
            return arg
    return arg


async def main() -> None:
    arg = sys.argv[1] if len(sys.argv) > 1 else ""
    if not arg:
        print(__doc__)
        sys.exit(1)

    sku = resolve_sku(arg)
    adapter = LiverpoolAdapter()
    try:
        product = await adapter.get_item_detail(sku)
    finally:
        await adapter.close()

    if product is None:
        print(f"PDP para SKU {sku}: 404/410 (no encontrado en Liverpool)")
        sys.exit(1)

    print("═" * 60)
    print(f"SKU:            {product.external_id}")
    print(f"Producto:       {product.title}")
    print(f"Precio (PDP):   ${product.current_price:,.2f} MXN")
    print(f"Ref. oficial:   ${product.official_reference_price:,.2f} MXN"
          if product.official_reference_price else "Ref. oficial:   (sin precio de referencia)")
    if product.official_reference_price and product.official_reference_price > 0:
        pct = (product.official_reference_price - product.current_price) / product.official_reference_price * 100
        print(f"Descuento:      {pct:.1f}% (segun Liverpool)")
    print(f"URL:            {product.url}")
    print("═" * 60)

    with SessionLocal() as session:
        snap = (
            session.query(PriceSnapshotORM)
            .join(ProductORM)
            .filter(ProductORM.external_id == sku)
            .order_by(PriceSnapshotORM.timestamp.desc())
            .first()
        )
        if snap is not None:
            print(f"\nHawkeye capturo:  ${snap.price:,.2f} MXN (ref ${snap.official_reference_price:,.2f}, "
                  f"{snap.reference_type}, {snap.discount_percentage:.1f}%)")
            live = product.current_price or 0
            delta = (live - snap.price) / snap.price * 100 if snap.price else 0
            print(f"Diferencia vs captura: {delta:+.1f}%")


if __name__ == "__main__":
    asyncio.run(main())