FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt ./
RUN python -m pip install --no-cache-dir -r requirements.txt
COPY shop.py care.py reseller.py supplier.py schema.py worker.py restock.py stars.py fulfillment.py purchase.py stars_sandbox.py refunds.py refund_approval.py customer_credit.py support_contact.py catalog_snapshot.py live_commerce.py supplier_checkout.py supplier_balance.py supplier_balance_alert.py background.py telegram_admin.py pricing.py supplier_restock.py cart.py wallet.py catalog_ui.py order_export.py bot_locale.py order_costs.py product_details.py telegram_ui.py product_categories.py supplier_health.py internal_inventory.py financial_ledger.py warranty_attachments.py warranty_telegram.py terms.py terms_ui.py brand.py ./
ENV PYTHONUNBUFFERED=1 SHOP_DB=/data/shop.sqlite
VOLUME ["/data"]
CMD ["python", "shop.py"]
