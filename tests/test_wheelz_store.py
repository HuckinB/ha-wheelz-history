import importlib.util
import unittest
from pathlib import Path

_PKG_DIR = Path(__file__).parent.parent / "custom_components" / "wheelz_history"


import sys  # noqa: E402


def _load(name: str, filename: str):
    spec = importlib.util.spec_from_file_location(name, _PKG_DIR / filename)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


_wheelz_models = _load("wheelz_models", "models.py")
_store_src = (_PKG_DIR / "store.py").read_text().replace("from .models import Drive", "from wheelz_models import Drive")
_store_spec = importlib.util.spec_from_loader("wheelz_store", loader=None)
_wheelz_store = importlib.util.module_from_spec(_store_spec)
sys.modules["wheelz_store"] = _wheelz_store
exec(compile(_store_src, str(_PKG_DIR / "store.py"), "exec"), _wheelz_store.__dict__)

Drive = _wheelz_models.Drive
WheelzStore = _wheelz_store.WheelzStore


def make_drive(id_, username, start_ts, end_ts, **kw):
    return Drive(
        id=id_,
        username=username,
        start_ts=start_ts,
        end_ts=end_ts,
        start_lat=53.8,
        start_lon=-1.7,
        end_lat=53.81,
        end_lon=-1.68,
        distance_mi=1.4,
        max_speed_mph=37,
        avg_speed_mph=6,
        duration_s=end_ts - start_ts,
        **kw,
    )


class TestWheelzStore(unittest.TestCase):
    def setUp(self):
        self.store = WheelzStore(":memory:")
        self.store.open()

    def tearDown(self):
        self.store.close()

    def test_add_and_count_drives(self):
        drives = [
            make_drive("a", "brandon", 1000, 1600),
            make_drive("b", "brandon", 2000, 2500),
        ]
        added = self.store.add_drives(drives)
        self.assertEqual(added, 2)
        self.assertEqual(self.store.count(), 2)

    def test_dedupe_on_reinsert(self):
        drives = [make_drive("a", "brandon", 1000, 1600)]
        self.store.add_drives(drives)
        added_again = self.store.add_drives(drives)
        self.assertEqual(added_again, 0)
        self.assertEqual(self.store.count(), 1)

    def test_drives_range_filter(self):
        self.store.add_drives([
            make_drive("a", "brandon", 1000, 1600),
            make_drive("b", "brandon", 5000, 5600),
        ])
        rows = self.store.drives(["brandon"], 0, 2000)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["id"], "a")

    def test_purge(self):
        self.store.add_drives([
            make_drive("a", "brandon", 1000, 1600),
            make_drive("b", "brandon", 9000, 9600),
        ])
        removed = self.store.purge(5000)
        self.assertEqual(removed, 1)
        self.assertEqual(self.store.count(), 1)

    def test_upsert_friend(self):
        self.store.upsert_friend(
            "sgtbreadstick", "Kieran", total_miles=2903.9, total_drives=329
        )
        friends = self.store.friends()
        self.assertEqual(len(friends), 1)
        self.assertEqual(friends[0]["display_name"], "Kieran")
        self.assertEqual(friends[0]["total_drives"], 329)

    def test_upsert_friend_keeps_old_stats_when_new_is_none(self):
        self.store.upsert_friend("sgtbreadstick", "Kieran", total_miles=100)
        self.store.upsert_friend("sgtbreadstick", "Kieran", is_driving=True)
        friends = self.store.friends()
        self.assertEqual(friends[0]["total_miles"], 100)
        self.assertEqual(friends[0]["is_driving"], 1)

    def test_driving_usernames(self):
        self.store.upsert_friend("abdulb2003", "Abdul B", is_driving=True)
        self.store.upsert_friend("sgtbreadstick", "Kieran", is_driving=False)
        self.assertEqual(self.store.driving_usernames(), ["abdulb2003"])

    def test_update_live_only_touches_known_friend(self):
        self.store.upsert_friend("abdulb2003", "Abdul B", is_driving=True)
        self.store.update_live(
            "abdulb2003", is_driving=True, lat=53.77, lon=-1.77, heading=110.3,
            speed_mph=19.4, last_seen_ts=1797183760,
        )
        f = self.store.friends()[0]
        self.assertAlmostEqual(f["last_lat"], 53.77)
        self.assertAlmostEqual(f["last_heading"], 110.3)
        self.assertAlmostEqual(f["last_speed_mph"], 19.4)

    def test_update_live_stopped_driving(self):
        self.store.upsert_friend("abdulb2003", "Abdul B", is_driving=True, last_lat=53.77)
        self.store.update_live("abdulb2003", is_driving=False)
        f = self.store.friends()[0]
        self.assertEqual(f["is_driving"], 0)
        self.assertAlmostEqual(f["last_lat"], 53.77)  # last known position kept

    def test_update_live_stores_route(self):
        import json
        self.store.upsert_friend("abdulb2003", "Abdul B", is_driving=True)
        self.store.update_live(
            "abdulb2003", is_driving=True, route_points=[(53.80, -1.81), (53.77, -1.77)],
        )
        f = self.store.friends()[0]
        self.assertEqual(json.loads(f["last_route_json"]), [[53.80, -1.81], [53.77, -1.77]])

    def test_update_live_route_is_capped(self):
        self.store.upsert_friend("abdulb2003", "Abdul B", is_driving=True)
        long_route = [(float(i), float(i)) for i in range(1000)]
        self.store.update_live("abdulb2003", is_driving=True, route_points=long_route)
        import json
        f = self.store.friends()[0]
        stored = json.loads(f["last_route_json"])
        self.assertEqual(len(stored), self.store.MAX_ROUTE_POINTS)
        self.assertEqual(stored[-1], [999.0, 999.0])  # kept the most recent end


if __name__ == "__main__":
    unittest.main()
