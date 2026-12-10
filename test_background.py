import unittest
from threading import Event
from unittest.mock import Mock

from background import background


class BackgroundTests(unittest.TestCase):
    def test_blocked_fulfillment_does_not_block_catalog_or_caller(self):
        delivering, refreshed, release = Event(), Event(), Event()

        def work(call):
            delivering.set()
            release.wait(4)

        commerce = Mock()
        commerce.work.side_effect = work
        commerce.refresh.side_effect = refreshed.set
        with background(commerce, Mock(), refresh=commerce.refresh):
            try:
                self.assertTrue(delivering.wait(2))
                self.assertTrue(refreshed.wait(2))
            finally:
                release.set()
        commerce.work.assert_called_once()
