FROM python:3.11-slim
WORKDIR /app
COPY shop.py care.py supplier.py schema.py worker.py restock.py ./
ENV PYTHONUNBUFFERED=1 SHOP_DB=/data/shop.sqlite
VOLUME ["/data"]
CMD ["python", "shop.py"]
