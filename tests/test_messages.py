import unittest

from registration_watcher.errors import MessageCatalogError
from registration_watcher.messages import MessageCatalog
from tests.support import load_real_message_catalog


class MessageCatalogTests(unittest.TestCase):
    def test_real_catalog_renders_a_message(self):
        rendered_text = load_real_message_catalog().render("monitoring_failure_alert", failure_count=5)
        self.assertIn("5", rendered_text)

    def test_missing_keys_are_rejected_at_creation(self):
        with self.assertRaises(MessageCatalogError):
            MessageCatalog({"startup_message": "only one"})

    def test_unknown_key_and_missing_placeholder_are_rejected(self):
        catalog = load_real_message_catalog()
        with self.assertRaises(MessageCatalogError):
            catalog.render("unknown_key")
        with self.assertRaises(MessageCatalogError):
            catalog.render("opening_alert")


if __name__ == "__main__":
    unittest.main()
