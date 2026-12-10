import tempfile
import unittest
from pathlib import Path

from shop import Shop
from stars import Stars


class StarsTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.shop = Shop(Path(folder.name) / "shop.sqlite")
        self.shop.seed()
        self.stars = Stars(self.shop, bytes(32))
        self.order, _ = self.shop.checkout(12, 1, 1)
        invoice = self.stars.invoice(12, self.order, 100)
        self.query = {
            "id": "query", "invoice_payload": invoice["payload"], "currency": "XTR",
            "total_amount": 100, "telegram_payment_charge_id": "charge",
        }

    def test_validate_and_enqueue_once(self):
        self.assertFalse(self.stars.precheckout(13, self.query))
        self.assertFalse(self.stars.precheckout(12, dict(self.query, total_amount=99)))
        self.assertTrue(self.stars.precheckout(12, self.query))
        self.assertFalse(self.stars.precheckout(12, dict(self.query, id="other-query")))
        for _ in range(2):
            self.assertEqual(self.stars.paid(12, self.query), self.order)
        self.assertEqual(self.shop.financial_ledger.totals("XTR"), {"SALE": 100})
        with self.assertRaises(ValueError):
            self.stars.paid(12, dict(self.query, telegram_payment_charge_id="other-charge"))
        restarted = Stars(self.shop, bytes(32))
        self.assertTrue(restarted.prepare_delivery(self.order, "Mã thử"))
        self.assertFalse(restarted.prepare_delivery(self.order, "Mã khác"))
        sent = []
        self.assertTrue(restarted.deliver_one(lambda *a, **kw: sent.append(kw)))
        self.assertFalse(self.stars.deliver_one(lambda *a, **kw: self.fail("Duplicate delivery")))
        self.assertEqual(sent[0]["chat_id"], 12)

    def test_transport_timeout_is_not_retried(self):
        self.stars.precheckout(12, self.query)
        self.stars.paid(12, self.query)
        self.stars.prepare_delivery(self.order, "Mã thử")

        def timeout(*args, **kwargs):
            raise TimeoutError

        self.assertFalse(self.stars.deliver_one(timeout))
        self.assertFalse(Stars(self.shop, bytes(32)).deliver_one(lambda *a, **kw: self.fail("Unsafe retry")))

    def test_stale_sending_job_after_worker_crash_is_exposed_for_manual_review(self):
        from contextlib import closing

        self.stars.precheckout(12, self.query)
        self.stars.paid(12, self.query)
        self.stars.prepare_delivery(self.order, "fixture-content")
        with closing(self.shop.connect()) as db, db:
            db.execute(
                "UPDATE stars_jobs SET state='SENDING', sending_at="
                "datetime('now','-121 seconds') WHERE order_id=?", (self.order,),
            )

        restarted = Stars(self.shop, bytes(32))
        self.assertEqual(restarted.history(12)[0]["state"], "SENDING")
        self.assertFalse(restarted.deliver_one(lambda *a, **kw: self.fail("Unsafe replay")))
        self.assertEqual(restarted.history(12)[0]["state"], "NEEDS_REVIEW")
        self.assertEqual(
            restarted.review_delivery(self.order, "confirm-sent", "Checked Telegram history"),
            "SENT",
        )

    def test_telegram_update_routes(self):
        sent = []
        call = lambda method, **body: sent.append((method, body))
        query = dict(self.query, **{"from": {"id": 12}})
        self.assertTrue(self.stars.handle_update({"pre_checkout_query": query}, call))
        self.assertEqual(sent, [
            ("answerPreCheckoutQuery", {"pre_checkout_query_id": "query", "ok": True})
        ])
        update = {"message": {"from": {"id": 12}, "successful_payment": self.query}}
        self.assertTrue(self.stars.handle_update(update, call))
        self.assertTrue(self.stars.prepare_delivery(self.order, "Mã thử"))

    def test_precheckout_rejection_uses_customer_language(self):
        sent = []
        self.shop.languages.set(12, "en")
        self.stars.handle_update({"pre_checkout_query": dict(
            self.query, total_amount=99, **{"from": {"id": 12}}
        )}, lambda method, **body: sent.append((method, body)))

        self.assertEqual(sent[0][1]["ok"], False)
        self.assertEqual(sent[0][1]["error_message"], "This order is no longer available.")

    def test_delivery_is_encrypted_and_wrong_key_cannot_send(self):
        from contextlib import closing

        self.stars.precheckout(12, self.query)
        self.stars.paid(12, self.query)
        self.stars.prepare_delivery(self.order, "fixture-secret")
        with closing(self.shop.connect()) as db:
            saved = db.execute("SELECT body, encrypted FROM stars_jobs").fetchone()
            self.assertEqual(saved["encrypted"], 1)
            self.assertNotIn(b"fixture-secret", saved["body"])
        wrong_key = Stars(self.shop, b"x" * 32)
        self.assertFalse(wrong_key.deliver_one(lambda *a, **kw: self.fail("Wrong key sent")))
        with closing(self.shop.connect()) as db:
            self.assertEqual(
                db.execute("SELECT state FROM stars_jobs").fetchone()[0], "NEEDS_REVIEW",
            )

    def test_history_is_owner_scoped_and_review_allows_explicit_retry(self):
        self.assertEqual(self.stars.history(13), [])
        self.assertEqual(self.stars.history(12)[0]["state"], "WAITING_PAYMENT")
        self.stars.precheckout(12, self.query)
        self.stars.paid(12, self.query)
        self.stars.prepare_delivery(self.order, "fixture-content")

        def failure(*args, **kwargs):
            raise OSError

        self.assertFalse(self.stars.deliver_one(failure))
        self.assertEqual(self.stars.history(12)[0]["state"], "NEEDS_REVIEW")
        self.assertEqual(self.stars.review_delivery(self.order, "retry", "Sandbox chat checked"), "READY")
        self.assertTrue(self.stars.deliver_one(lambda *a, **kw: None))
        self.assertEqual(self.stars.history(12)[0]["state"], "SENT")
        with self.assertRaises(ValueError):
            self.stars.review_delivery(self.order, "retry", "Sandbox chat checked")
