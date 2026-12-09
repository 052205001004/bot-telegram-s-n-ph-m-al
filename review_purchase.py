"""Check the known supplier order for a live BWD order without changing fulfillment."""
import argparse
import os

from fulfillment import Fulfillment
from purchase import PurchaseNeedsReview, lookup_order
from shop import Shop
from stars import Stars


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("order")
    args = parser.parse_args()
    try:
        key = bytes.fromhex(os.getenv("LIVE_DELIVERY_KEY", ""))
        if len(key) != 32 or not os.getenv("CANBOSO_API_KEY"):
            raise ValueError("Cần cấu hình khóa mã hóa và khóa CanBoSo live.")
        shop = Shop(os.getenv("LIVE_SHOP_DB", "shop-live.sqlite"))
        flow = Fulfillment(Stars(shop, key))
        result = flow.reconcile(args.order, lambda code: lookup_order(os.environ["CANBOSO_API_KEY"], code))
        print(f"{result.code} · {result.status} · số lượng {result.quantity}")
    except (ValueError, PurchaseNeedsReview) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
