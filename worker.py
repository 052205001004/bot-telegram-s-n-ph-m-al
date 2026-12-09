"""Process queued mock orders without Telegram or supplier credentials."""
import os
from time import sleep

from shop import Shop


def main():
    if os.getenv("SHOP_MODE", "MOCK") != "MOCK":
        raise SystemExit("Worker giả lập chỉ chạy trong chế độ MOCK.")
    shop = Shop(os.getenv("SHOP_DB", "shop.sqlite"))
    while True:
        if shop.fulfill_mock() is None:
            sleep(1)


if __name__ == "__main__":
    main()
