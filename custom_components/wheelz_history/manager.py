"""Polling runtime: pulls Wheelz drives/overview and writes them to the store."""
from __future__ import annotations

import logging
from datetime import datetime, timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from .client import WheelzApiError, WheelzClient
from .const import CONF_EXCLUDED_FRIENDS, CONF_REFRESH_TOKEN, CONF_RETENTION_DAYS, CONF_USERNAME
from .models import Drive, Friend, LivePosition
from .store import WheelzStore

_LOGGER = logging.getLogger(__name__)

DEFAULT_RETENTION_DAYS = 365


class WheelzManager:
    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        store: WheelzStore,
        client: WheelzClient,
    ) -> None:
        self.hass = hass
        self.entry = entry
        self.store = store
        self.client = client
        # Everyone getFriendsOverview told us about, as of the last poll.
        # Tracking is automatic - no need to list usernames by hand.
        self._known_friends: list[str] = []

    @property
    def username(self) -> str:
        return self.entry.data[CONF_USERNAME]

    @property
    def friend_usernames(self) -> list[str]:
        excluded = set(self.entry.options.get(CONF_EXCLUDED_FRIENDS, []))
        return [u for u in self._known_friends if u not in excluded]

    @property
    def retention_days(self) -> int:
        return int(self.entry.options.get(CONF_RETENTION_DAYS, DEFAULT_RETENTION_DAYS))

    # -- overview (live position + friend list) ------------------------
    async def async_poll_overview(self, _now: datetime | None = None) -> None:
        try:
            friends_raw = await self.client.async_get_friends_overview(self.username)
        except WheelzApiError:
            _LOGGER.exception("Wheelz getFriendsOverview failed")
            return

        friends = [Friend.from_api(raw) for raw in friends_raw]
        self._known_friends = [f.username for f in friends]
        await self.hass.async_add_executor_job(self._write_friends, friends)
        await self._async_persist_refresh_token()

    def _write_friends(self, friends: list[Friend]) -> None:
        now_ts = dt_util.utcnow().timestamp()
        for f in friends:
            live = f.live
            self.store.upsert_friend(
                f.username,
                f.display_name,
                total_miles=f.stats_total_miles,
                total_hours=f.stats_total_hours,
                total_drives=f.stats_total_drives,
                last_lat=live.lat if live else None,
                last_lon=live.lon if live else None,
                last_seen_ts=now_ts if (live and live.is_driving) else None,
                is_driving=bool(live and live.is_driving),
            )

    # -- fast live-position poll, only while someone is actually driving ----
    async def async_poll_live(self, _now: datetime | None = None) -> None:
        driving = await self.hass.async_add_executor_job(self.store.driving_usernames)
        if not driving:
            return
        for friend_username in driving:
            try:
                raw_live = await self.client.async_watch_live_drive(self.username, friend_username)
            except WheelzApiError:
                _LOGGER.exception("Wheelz watchLiveDrive failed for %s", friend_username)
                continue
            live = LivePosition.from_api(friend_username, raw_live)
            await self.hass.async_add_executor_job(self._write_live, live)

    def _write_live(self, live: LivePosition) -> None:
        self.store.update_live(
            live.username,
            is_driving=live.is_driving,
            lat=live.lat,
            lon=live.lon,
            heading=live.heading,
            speed_mph=live.speed_mph,
            last_seen_ts=dt_util.utcnow().timestamp() if live.is_driving else None,
            route_points=live.route_points or None,
        )

    # -- finished drives (own + each tracked friend) -------------------
    async def async_poll_drives(self, _now: datetime | None = None) -> None:
        all_drives: list[Drive] = []
        try:
            own_raw = await self.client.async_get_drives(self.username)
            all_drives += [Drive.from_api(r, source="own") for r in own_raw]
        except WheelzApiError:
            _LOGGER.exception("Wheelz getDrives failed")

        for friend_username in self.friend_usernames:
            try:
                raw = await self.client.async_get_friend_drives(self.username, friend_username)
                all_drives += [Drive.from_api(r, source="friend") for r in raw]
            except WheelzApiError:
                _LOGGER.exception("Wheelz getFriendDrives failed for %s", friend_username)

        if all_drives:
            added = await self.hass.async_add_executor_job(self.store.add_drives, all_drives)
            if added:
                _LOGGER.debug("Stored %s new Wheelz drives", added)
        await self._async_persist_refresh_token()

    async def _async_persist_refresh_token(self) -> None:
        """Firebase rotates the refresh token on every exchange; keep the entry current."""
        new_token = self.client._auth.current_refresh_token  # noqa: SLF001
        if new_token and new_token != self.entry.data.get(CONF_REFRESH_TOKEN):
            self.hass.config_entries.async_update_entry(
                self.entry, data={**self.entry.data, CONF_REFRESH_TOKEN: new_token}
            )

    # -- retention -------------------------------------------------------
    async def async_purge(self, _now: datetime | None = None) -> int:
        cutoff = (dt_util.utcnow() - timedelta(days=self.retention_days)).timestamp()
        removed = await self.hass.async_add_executor_job(self.store.purge, cutoff)
        if removed:
            _LOGGER.info("Purged %s Wheelz drives older than %s days", removed, self.retention_days)
        return removed

    async def async_shutdown(self) -> None:
        await self.hass.async_add_executor_job(self.store.close)
