import os
import unittest

from gr7_presence.single_instance import SingleInstance


class SingleInstanceTest(unittest.TestCase):
    def test_second_copy_asks_the_first_to_show(self):
        name = f"GR7PresenceTeste{os.getpid()}"
        first = SingleInstance(name)
        self.addCleanup(first.release)
        self.assertTrue(first.acquired)
        self.assertFalse(first.asked_to_show())
        second = SingleInstance(name)
        self.addCleanup(second.release)
        self.assertFalse(second.acquired)
        second.ask_to_show()
        self.assertTrue(first.asked_to_show())
        self.assertFalse(first.asked_to_show())         # um pedido, uma vez


if __name__ == "__main__":
    unittest.main()
