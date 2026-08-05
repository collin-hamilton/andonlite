import unittest

from andonlite.store import AndonStore


class StoreTests(unittest.TestCase):
    def test_oee_components(self) -> None:
        store = AndonStore(":memory:", ideal_cycle_s=5)
        store.start(0)
        for timestamp in range(5, 55, 5):
            store.count("reject" if timestamp == 50 else "good", timestamp)
        store.stop(60)
        snapshot = store.snapshot(100)
        self.assertAlmostEqual(0.6, snapshot["availability"])
        self.assertAlmostEqual(50 / 60, snapshot["performance"])
        self.assertAlmostEqual(0.9, snapshot["quality"])
        self.assertAlmostEqual(0.45, snapshot["oee"])

    def test_call_acknowledge_and_resolve(self) -> None:
        store = AndonStore(":memory:")
        call_id = store.call("maintenance", 10)
        store.acknowledge(call_id, 25)
        store.resolve(call_id, 40)
        snapshot = store.snapshot(50)
        self.assertEqual("resolved", snapshot["calls"][0]["status"])
        self.assertEqual(15, snapshot["average_response_s"])

    def test_invalid_transitions_are_rejected(self) -> None:
        store = AndonStore(":memory:")
        with self.assertRaises(ValueError):
            store.stop(1)
        store.start(2)
        with self.assertRaises(ValueError):
            store.start(3)
        call_id = store.call("quality", 4)
        store.resolve(call_id, 5)
        with self.assertRaises(ValueError):
            store.resolve(call_id, 6)


if __name__ == "__main__":
    unittest.main()

