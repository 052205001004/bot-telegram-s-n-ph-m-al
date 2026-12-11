"""Exercise the loopback admin page against the PostgreSQL reader fixture."""
import base64
import os
import sys
import tempfile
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
            connection.request("POST", "/storefront-reconciliation", headers={"Authorization": authorization})
            response = connection.getresponse()
            response.read()
            assert response.status == 404
        finally:
            connection.close()
            server.shutdown()
            worker.join()
        print("LOCAL_POSTGRES_ADMIN_READER=PASS; restricted role, redacted fixture, read-only route")


if __name__ == "__main__":
    main()
