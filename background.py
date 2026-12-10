"""Run Stars fulfillment and catalog refresh apart from Telegram polling."""
from contextlib import contextmanager
from logging import getLogger
from threading import Event, Thread

from supplier import CatalogError


def loop(stop, action, interval):
    while not stop.is_set():
        try:
            action()
        except CatalogError:
            getLogger(__name__).warning("CanBoSo catalog refresh failed")
            if stop.wait(60):
                return
            continue
        except Exception as exc:
            getLogger(__name__).error("Background job failed: %s", type(exc).__name__)
        if stop.wait(interval):
            return


@contextmanager
def background(commerce, call, *, refresh=False, notify=None):
    stop = Event()
    threads = []
    if commerce is not None:
        threads.append(Thread(target=loop, args=(stop, lambda: commerce.work(call), 1),
                              name="bwd-fulfillment", daemon=True))
        if refresh:
            threads.append(Thread(target=loop, args=(stop, commerce.refresh, 10),
                                  name="bwd-catalog", daemon=True))
    if notify is not None:
        threads.append(Thread(target=loop, args=(stop, lambda: notify(call), 2),
                              name="bwd-restock", daemon=True))
    for thread in threads:
        thread.start()
    try:
        yield
    finally:
        stop.set()
        for thread in threads:
            thread.join(timeout=2)
