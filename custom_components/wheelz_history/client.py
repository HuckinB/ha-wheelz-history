"""Thin async client for the Wheelz callable-function API."""
from __future__ import annotations

from .auth import WheelzAuth

USER_AGENT = "com.gigamow.Wheelz/5.12 iPhone/27.2.1 hw/iPhone18_2"


class WheelzApiError(Exception):
    """Raised when a Wheelz call returns an error payload."""


class WheelzClient:
    def __init__(self, session, base_url: str, auth: WheelzAuth) -> None:
        self._session = session
        self._base_url = base_url.rstrip("/")
        self._auth = auth

    async def _post(self, path: str, data: dict) -> dict:
        token = await self._auth.async_get_id_token()
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": USER_AGENT,
        }
        url = f"{self._base_url}/{path.lstrip('/')}"
        async with self._session.post(url, json={"data": data}, headers=headers) as resp:
            payload = await resp.json()
            if resp.status != 200 or "error" in payload:
                message = (payload.get("error", {}) or {}).get("message", "unknown")
                raise WheelzApiError(f"{path} failed: {message}")
            return payload.get("result", {})

    async def async_get_drives(
        self, username: str, *, limit: int = 20, omit_track_points: bool = True
    ) -> list[dict]:
        result = await self._post(
            "getDrives",
            {
                "username": username,
                "omitTrackPoints": omit_track_points,
                "sort": "latest",
                "limit": {
                    "@type": "type.googleapis.com/google.protobuf.Int64Value",
                    "value": str(limit),
                },
            },
        )
        return result.get("drives", [])

    async def async_get_owned_drive(self, username: str, drive_id: str) -> dict:
        return await self._post("getOwnedDrive", {"username": username, "driveId": drive_id})

    async def async_get_friends_overview(
        self, username: str, *, skip_watch: bool = True
    ) -> list[dict]:
        result = await self._post(
            "getFriendsOverview", {"username": username, "skipWatch": skip_watch}
        )
        return result.get("friends", [])

    async def async_get_friend_drives(
        self,
        username: str,
        friend_username: str,
        *,
        limit: int = 20,
        omit_track_points: bool = True,
    ) -> list[dict]:
        result = await self._post(
            "getFriendDrives",
            {
                "username": username,
                "friendUsername": friend_username,
                "omitTrackPoints": omit_track_points,
                "sort": "latest",
                "limit": {
                    "@type": "type.googleapis.com/google.protobuf.Int64Value",
                    "value": str(limit),
                },
            },
        )
        return result.get("drives", [])

    async def async_get_friend_heatmap(
        self, username: str, friend_username: str, *, url_only: bool = True
    ) -> dict:
        return await self._post(
            "getFriendHeatmap",
            {"username": username, "friendUsername": friend_username, "urlOnly": url_only},
        )

    async def async_watch_live_drive(self, username: str, driver_username: str) -> dict | None:
        """Live position for one driver, refreshed far more often than getFriendsOverview
        (observed ~2s server-side). Returns the raw 'live' dict, or None once they've
        stopped driving / there's nothing to watch."""
        result = await self._post(
            "watchLiveDrive", {"username": username, "driverUsername": driver_username}
        )
        return result.get("live")
