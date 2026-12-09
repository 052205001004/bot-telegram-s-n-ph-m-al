"""Reconcile a delivery after checking Telegram and stopping the sender."""
import argparse
import os

from shop import Shop
from stars import Stars


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("order")
    parser.add_argument("action", choices=("confirm-sent", "retry"))
    parser.add_argument("evidence", help="Short verification reference. Do not include credentials.")
    args = parser.parse_args()
    try:
        key = bytes.fromhex(os.environ.get("STARS_TEST_DELIVERY_KEY", ""))
        if len(key) != 32:
            raise ValueError("Cần khóa sandbox 32 byte.")
        shop = Shop(os.getenv("STARS_TEST_DB", "stars-test.sqlite"))
        print(Stars(shop, key).review_delivery(args.order, args.action, args.evidence))
    except ValueError as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
