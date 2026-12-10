import tempfile
import unittest
from pathlib import Path

from shop import Shop
from terms import Terms
from terms_ui import accept_terms_callback, terms_prompt


class TermsTelegramTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.terms = Terms(Shop(Path(self.temp.name) / "terms-ui.sqlite"))

    def callback(self, user=12, chat=12, chat_type="private", version=None):
        return {
            "id": "callback-fixture",
            "from": {"id": user},
            "message": {"chat": {"id": chat, "type": chat_type}},
            "data": f"terms:accept:{version}",
        }

    def test_terms_prompt_is_plain_text_and_unconfigured_terms_have_no_accept_button(self):
        empty = terms_prompt(self.terms, "en")
        self.assertIn("has not configured Terms", empty["text"])
        self.assertIsNone(empty["reply_markup"])

        document = self.terms.set_text("Owner-authored Terms <plain text>", 0, True)
        prompt = terms_prompt(self.terms, "en")
        self.assertIn("Owner-authored Terms <plain text>", prompt["text"])
        button = prompt["reply_markup"]["inline_keyboard"][0][0]
        self.assertEqual(button["callback_data"], f"terms:accept:{document['version']}")
        self.assertLessEqual(len(button["callback_data"].encode("utf-8")), 64)

    def test_accept_callback_is_private_user_scoped_and_rejects_stale_version(self):
        first = self.terms.set_text("Owner-authored Terms version 1", 0, True)
        self.assertTrue(accept_terms_callback(self.terms, self.callback(version=first["version"])))
        self.assertFalse(accept_terms_callback(
            self.terms, self.callback(user=12, chat=13, version=first["version"]),
        ))
        self.assertFalse(accept_terms_callback(
            self.terms, self.callback(user=12, chat=12, chat_type="group", version=first["version"]),
        ))
        self.assertTrue(self.terms.accepted(12))

        second = self.terms.set_text("Owner-authored Terms version 2", 0, True)
        self.assertFalse(self.terms.accepted(12))
        self.assertFalse(accept_terms_callback(self.terms, self.callback(version=first["version"])))
        self.assertTrue(accept_terms_callback(self.terms, self.callback(version=second["version"])))


if __name__ == "__main__":
    unittest.main()
