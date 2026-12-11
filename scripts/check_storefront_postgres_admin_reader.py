"""Exercise the loopback admin page against the PostgreSQL reader fixture."""
import base64
import json
import os
import platform
import sys
import tempfile
import time
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from admin_web import handler_for
from shop import Shop
from storefront_reconciliation import PostgresMockStorefrontReader


def main():
    order_id = os.environ["EXPECT_STORE_ORDER_ID"]
    assert len(order_id) == 36
    assert os.environ["WEB_STORE_LOCAL_ADMIN_DSN"]
    for unsafe_dsn in (
        "host=not-local.example dbname=postgres",
        "host=localhost dbname=postgres",
    ):
        try:
            PostgresMockStorefrontReader(unsafe_dsn)
        except ValueError:
            continue
        raise AssertionError("non-literal-loopback PostgreSQL targets must be rejected")
    reader = PostgresMockStorefrontReader.from_environment()
    snapshot = reader()
    assert any(order["id"] == order_id for order in snapshot["orders"]), "restricted reader returned the fixture order"

    with tempfile.TemporaryDirectory() as folder:
        shop = Shop(Path(folder) / "admin-reader.sqlite")
        shop.seed()
        password = "fixture-admin-password"
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler_for(
            shop, password, mode="MOCK", storefront_reconciliation_reader=reader))
        worker = Thread(target=server.serve_forever)
        worker.start()
        connection = HTTPConnection("127.0.0.1", server.server_port, timeout=4)
        authorization = "Basic " + base64.b64encode(f"admin:{password}".encode()).decode()
        try:
            connection.request("GET", "/storefront-reconciliation")
            response = connection.getresponse()
            assert response.status == 401
            response.read()
            connection.request("GET", "/storefront-reconciliation", headers={"Authorization": authorization})
            response = connection.getresponse()
            html = response.read().decode()
            assert response.status == 200
            assert order_id[-8:] in html
            assert "fulfilled" in html
            assert "180000" in html
            assert "159000" in html
            assert "delivered" in html
            assert "LOCAL-REVIEW-DETAILS-ONLY" not in html
            assert "MOCK:PRIVATE-DELIVERY" not in html
            samples_ms = []
            for _ in range(30):
                started = time.perf_counter_ns()
                connection.request("GET", "/storefront-reconciliation", headers={"Authorization": authorization})
                measured = connection.getresponse()
                measured_html = measured.read().decode()
                elapsed_ms = (time.perf_counter_ns() - started) / 1_000_000
                assert measured.status == 200 and order_id[-8:] in measured_html
                samples_ms.append(elapsed_ms)
            connection.request("POST", "/storefront-reconciliation", headers={"Authorization": authorization})
            response = connection.getresponse()
            response.read()
            assert response.status == 404
        finally:
            connection.close()
            server.shutdown()
            worker.join()
        ordered = sorted(samples_ms)
        print("LOCAL_BENCH_ENV " + json.dumps({
            "python": platform.python_version(),
            "os": platform.platform(),
            "requests": "serial localhost HTTP + local PostgreSQL connection; no external requests",
        }, sort_keys=True))
        print("LOCAL_BENCH_ADMIN_PG_HTTP " + json.dumps({
            "n": len(samples_ms),
            "mean_ms": round(sum(samples_ms) / len(samples_ms), 3),
            "median_ms": round(ordered[len(ordered) // 2], 3),
            "p95_ms": round(ordered[-2], 3),
            "max_ms": round(max(samples_ms), 3),
        }, sort_keys=True))
        print("LOCAL_POSTGRES_ADMIN_READER=PASS; restricted role, redacted fixture, read-only route")


if __name__ == "__main__":
    main()
