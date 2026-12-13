import importlib.util
import sys
import unittest
from pathlib import Path

_MODELS_PATH = Path(__file__).parent.parent / "custom_components" / "wheelz_history" / "models.py"
_spec = importlib.util.spec_from_file_location("wheelz_models", _MODELS_PATH)
_wheelz_models = importlib.util.module_from_spec(_spec)
sys.modules["wheelz_models"] = _wheelz_models
_spec.loader.exec_module(_wheelz_models)
Drive = _wheelz_models.Drive
Friend = _wheelz_models.Friend
LivePosition = _wheelz_models.LivePosition

SAMPLE_DRIVE = {
    "id": "5AC78AB3-DDF1-4833-9E76-131872042717",
    "username": "sgtbreadstick",
    "startTime": 1797176405039.95,
    "endTime": 1797177098069.4429,
    "startLatitude": 53.8021268502703,
    "startLongitude": -1.6767275400830723,
    "endLatitude": 53.812007195143536,
    "endLongitude": -1.6810855057051735,
    "distance": 1.4,
    "maxSpeed": 37,
    "averageSpeed": 6,
    "duration": 693,
    "carMake": "Ford",
    "carModel": "Focus Estate",
    "carYear": 2015,
    "vehicleId": "0A1DD89E-3E82-440D-A8E0-6C65DAB5A4A8",
    "driveRole": "driver",
    "driveCategory": "personal",
    "trackPointCount": 23,
    "peakLateralG": 0.19,
    "peakAccelerationG": 0.17,
    "peakBrakingG": 0.21,
    "peakCombinedG": 0.24,
    "turnsLeft": 3,
    "turnsRight": 4,
    "hardBrakingCount": 0,
    "hardAccelCount": 0,
    "stopCount": 6,
    "idleSeconds": 137,
    "elevationGainMeters": 26.4,
    "elevationLossMeters": 23.1,
    "speedBucketShares": [0.827, 0.173, 0, 0, 0],
    "canSeeSpeed": True,
}

SAMPLE_FRIEND = {
    "username": "abdulb2003",
    "displayName": "Abdul B",
    "firstName": "Abdul B",
    "live": {
        "isDriving": True,
        "lat": 53.8046926,
        "lng": -1.80751951,
        "heading": 244.7,
        "speedMph": 13.42164,
        "driveStartedAt": 1797178959000,
        "driveSessionId": "abdulb2003-1797178959000",
        "batteryPercent": None,
    },
    "stats": {"totalMiles": 7734.5, "totalHours": 217.4, "totalDrives": 373},
}

SAMPLE_FRIEND_OFFLINE = {
    "username": "nathan7471",
    "displayName": "Nathan",
    "live": None,
    "stats": {"totalMiles": 2755.1, "totalHours": 114.4, "totalDrives": 229},
}


class TestDrive(unittest.TestCase):
    def test_from_api_converts_ms_to_seconds(self):
        d = Drive.from_api(SAMPLE_DRIVE, source="friend")
        self.assertAlmostEqual(d.start_ts, 1797176405.03995, places=2)
        self.assertAlmostEqual(d.end_ts, 1797177098.0694429, places=2)
        self.assertEqual(d.duration_s, 693)
        self.assertEqual(d.source, "friend")

    def test_from_api_fields(self):
        d = Drive.from_api(SAMPLE_DRIVE)
        self.assertEqual(d.id, "5AC78AB3-DDF1-4833-9E76-131872042717")
        self.assertEqual(d.vehicle_make, "Ford")
        self.assertEqual(d.vehicle_model, "Focus Estate")
        self.assertEqual(d.stop_count, 6)
        self.assertEqual(d.speed_bucket_shares[0], 0.827)


# A real /watchLiveDrive response's "live" object - same shape getFriendsOverview
# embeds per-friend, but fetched here on its own, polled every ~2s while driving.
SAMPLE_WATCH_LIVE = {
    "isDriving": True,
    "activityState": "driving",
    "shareLevel": "full",
    "username": "abdulb2003",
    "displayName": "Abdul B",
    "driveRole": "driver",
    "canSeeSpeed": True,
    "speedMph": 19.43900766134262,
    "driveStartedAt": 1797183042851,
    "lat": 53.7764709,
    "lng": -1.77499755,
    "heading": 110.30000305175781,
    "driveSessionId": "abdulb2003-1797183042851",
    "routePoints": [
        {"lat": 53.80461144, "lng": -1.81155692, "t": 1797183142, "speedMph": 10.04},
        {"lat": 53.7764709, "lng": -1.77499755, "t": 1797183760, "speedMph": 19.44},
    ],
}


class TestWatchLiveDrive(unittest.TestCase):
    def test_parses_like_overview_live(self):
        live = LivePosition.from_api("abdulb2003", SAMPLE_WATCH_LIVE)
        self.assertTrue(live.is_driving)
        self.assertAlmostEqual(live.lat, 53.7764709)
        self.assertAlmostEqual(live.lon, -1.77499755)
        self.assertAlmostEqual(live.heading, 110.30000305175781)
        self.assertAlmostEqual(live.drive_started_ts, 1797183042.851)
        self.assertEqual(len(live.route_points), 2)
        self.assertAlmostEqual(live.route_points[-1][0], 53.7764709)
        self.assertAlmostEqual(live.route_points[-1][1], -1.77499755)

    def test_stopped_driving_is_none(self):
        live = LivePosition.from_api("abdulb2003", None)
        self.assertFalse(live.is_driving)
        self.assertIsNone(live.lat)


class TestFriend(unittest.TestCase):
    def test_live_friend(self):
        f = Friend.from_api(SAMPLE_FRIEND)
        self.assertEqual(f.username, "abdulb2003")
        self.assertTrue(f.live.is_driving)
        self.assertAlmostEqual(f.live.lat, 53.8046926)
        self.assertAlmostEqual(f.live.drive_started_ts, 1797178959.0)
        self.assertEqual(f.stats_total_drives, 373)

    def test_offline_friend(self):
        f = Friend.from_api(SAMPLE_FRIEND_OFFLINE)
        self.assertFalse(f.live.is_driving)
        self.assertIsNone(f.live.lat)


if __name__ == "__main__":
    unittest.main()
