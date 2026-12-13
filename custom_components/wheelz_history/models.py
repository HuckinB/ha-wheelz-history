"""Pure-Python models for Wheelz data. No Home Assistant imports here."""
from __future__ import annotations

from dataclasses import dataclass, field


def _ms_to_s(value: float | int | None) -> float | None:
    """Wheelz timestamps are epoch milliseconds (sometimes fractional)."""
    if value is None:
        return None
    return value / 1000.0


@dataclass
class Drive:
    """A single finished Wheelz drive (own or a friend's)."""

    id: str
    username: str
    start_ts: float  # epoch seconds
    end_ts: float
    start_lat: float
    start_lon: float
    end_lat: float
    end_lon: float
    distance_mi: float
    max_speed_mph: float
    avg_speed_mph: float
    duration_s: float
    vehicle_id: str | None = None
    vehicle_make: str | None = None
    vehicle_model: str | None = None
    vehicle_year: int | None = None
    drive_role: str | None = None
    drive_category: str | None = None
    track_point_count: int = 0
    peak_lateral_g: float | None = None
    peak_accel_g: float | None = None
    peak_braking_g: float | None = None
    peak_combined_g: float | None = None
    turns_left: int = 0
    turns_right: int = 0
    hard_braking_count: int = 0
    hard_accel_count: int = 0
    stop_count: int = 0
    idle_seconds: int = 0
    elevation_gain_m: float | None = None
    elevation_loss_m: float | None = None
    speed_bucket_shares: list[float] = field(default_factory=list)
    can_see_speed: bool = True
    source: str = "own"  # "own" or "friend"

    @classmethod
    def from_api(cls, raw: dict, *, source: str = "own") -> "Drive":
        return cls(
            id=raw["id"],
            username=raw["username"],
            start_ts=_ms_to_s(raw.get("startTime")) or 0.0,
            end_ts=_ms_to_s(raw.get("endTime")) or 0.0,
            start_lat=raw.get("startLatitude", 0.0),
            start_lon=raw.get("startLongitude", 0.0),
            end_lat=raw.get("endLatitude", 0.0),
            end_lon=raw.get("endLongitude", 0.0),
            distance_mi=raw.get("distance", 0.0),
            max_speed_mph=raw.get("maxSpeed", 0.0),
            avg_speed_mph=raw.get("averageSpeed", 0.0),
            duration_s=raw.get("duration", 0.0),
            vehicle_id=raw.get("vehicleId"),
            vehicle_make=raw.get("vehicleMake") or raw.get("carMake"),
            vehicle_model=raw.get("vehicleModel") or raw.get("carModel"),
            vehicle_year=raw.get("vehicleYear") or raw.get("carYear"),
            drive_role=raw.get("driveRole"),
            drive_category=raw.get("driveCategory"),
            track_point_count=raw.get("trackPointCount", 0),
            peak_lateral_g=raw.get("peakLateralG"),
            peak_accel_g=raw.get("peakAccelerationG"),
            peak_braking_g=raw.get("peakBrakingG"),
            peak_combined_g=raw.get("peakCombinedG"),
            turns_left=raw.get("turnsLeft", 0),
            turns_right=raw.get("turnsRight", 0),
            hard_braking_count=raw.get("hardBrakingCount", 0),
            hard_accel_count=raw.get("hardAccelCount", 0),
            stop_count=raw.get("stopCount", 0),
            idle_seconds=raw.get("idleSeconds", 0),
            elevation_gain_m=raw.get("elevationGainMeters"),
            elevation_loss_m=raw.get("elevationLossMeters"),
            speed_bucket_shares=list(raw.get("speedBucketShares") or []),
            can_see_speed=raw.get("canSeeSpeed", True),
            source=source,
        )


@dataclass
class LivePosition:
    """A friend's (or own) live driving position, from getFriendsOverview."""

    username: str
    is_driving: bool
    lat: float | None
    lon: float | None
    heading: float | None
    speed_mph: float | None
    drive_started_ts: float | None
    drive_session_id: str | None
    battery_percent: float | None = None
    route_points: list[tuple[float, float]] = field(default_factory=list)

    @classmethod
    def from_api(cls, username: str, live: dict | None) -> "LivePosition":
        if not live:
            return cls(
                username=username,
                is_driving=False,
                lat=None,
                lon=None,
                heading=None,
                speed_mph=None,
                drive_started_ts=None,
                drive_session_id=None,
                route_points=[],
            )
        return cls(
            username=username,
            is_driving=bool(live.get("isDriving")),
            lat=live.get("lat"),
            lon=live.get("lng"),
            heading=live.get("heading"),
            speed_mph=live.get("speedMph"),
            drive_started_ts=_ms_to_s(live.get("driveStartedAt")),
            drive_session_id=live.get("driveSessionId"),
            battery_percent=live.get("batteryPercent"),
            route_points=[
                (p["lat"], p["lng"]) for p in (live.get("routePoints") or [])
                if p.get("lat") is not None and p.get("lng") is not None
            ],
        )


@dataclass
class Friend:
    """A Wheelz friend, from getFriendsOverview."""

    username: str
    display_name: str
    stats_total_miles: float | None = None
    stats_total_hours: float | None = None
    stats_total_drives: int | None = None
    live: LivePosition | None = None

    @classmethod
    def from_api(cls, raw: dict) -> "Friend":
        username = raw["username"]
        stats = raw.get("stats") or {}
        return cls(
            username=username,
            display_name=raw.get("displayName") or raw.get("firstName") or username,
            stats_total_miles=stats.get("totalMiles"),
            stats_total_hours=stats.get("totalHours"),
            stats_total_drives=stats.get("totalDrives"),
            live=LivePosition.from_api(username, raw.get("live")),
        )
