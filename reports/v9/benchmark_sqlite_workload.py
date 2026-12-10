"""Repeatable local-only BWD SQLite write/read/export workload; never touches production data."""
import tempfile
from pathlib import Path
import sys
from contextlib import closing
from statistics import median
from time import perf_counter

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from order_export import export_admin_orders
from shop import Shop


def run(iterations=250):
    with tempfile.TemporaryDirectory(prefix="bwd-sqlite-bench-") as folder:
        shop = Shop(Path(folder) / "benchmark.sqlite")
        shop.seed()
        with closing(shop.connect()) as db, db:
            db.execute("UPDATE products SET stock=? WHERE id=1", (iterations + 1,))
        writes = []
        for owner in range(1, iterations + 1):
            start = perf_counter()
            order, _ = shop.checkout(owner, 1, 1)
            shop.confirm_mock(owner, order)
            writes.append((perf_counter() - start) * 1000)

        start = perf_counter()
        with closing(shop.connect()) as db:
            count = db.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
            page = db.execute("SELECT id,total FROM orders ORDER BY rowid DESC LIMIT 50").fetchall()
        query_ms = (perf_counter() - start) * 1000
        start = perf_counter()
        workbook = export_admin_orders(shop, format_name="xlsx")
        export_ms = (perf_counter() - start) * 1000
        if count != iterations or len(page) != min(50, iterations) or not workbook.startswith(b"PK"):
            raise RuntimeError("benchmark workload produced invalid records/export")
        return {
            "iterations": iterations,
            "write_pair_ms_median": round(median(writes), 3),
            "write_pair_ms_p95_sample": round(sorted(writes)[int((len(writes) - 1) * .95)], 3),
            "orders_query_ms": round(query_ms, 3),
            "xlsx_export_ms": round(export_ms, 3),
            "xlsx_bytes": len(workbook),
        }


if __name__ == "__main__":
    for index in range(1, 4):
        print({"run": index, **run()})
