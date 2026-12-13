"""Wheelz History: keeps friends' Wheelz drive data for later review."""
from __future__ import annotations

from datetime import timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_track_time_change, async_track_time_interval
from homeassistant.helpers.typing import ConfigType

from .auth import WheelzAuth
from .client import WheelzClient
from .const import (
    CONF_API_KEY,
    CONF_BASE_URL,
    CONF_REFRESH_TOKEN,
    DB_DIR,
    DB_FILE,
    DEFAULT_API_KEY,
    DEFAULT_BASE_URL,
    DOMAIN,
    DRIVES_POLL_SECONDS,
    LIVE_WATCH_POLL_SECONDS,
    OVERVIEW_POLL_SECONDS,
)
from .manager import WheelzManager
from .store import WheelzStore

type WheelzConfigEntry = ConfigEntry[WheelzManager]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    return True


async def async_setup_entry(hass: HomeAssistant, entry: WheelzConfigEntry) -> bool:
    store = WheelzStore(hass.config.path(DB_DIR, DB_FILE))
    await hass.async_add_executor_job(store.open)

    session = async_get_clientsession(hass)
    auth = WheelzAuth(
        session,
        entry.data.get(CONF_API_KEY, DEFAULT_API_KEY),
        entry.data[CONF_REFRESH_TOKEN],
    )
    client = WheelzClient(session, entry.data.get(CONF_BASE_URL, DEFAULT_BASE_URL), auth)

    manager = WheelzManager(hass, entry, store, client)
    entry.runtime_data = manager

    # Prime once at startup, then poll on their own cadences.
    await manager.async_poll_overview()
    await manager.async_poll_drives()

    entry.async_on_unload(
        async_track_time_interval(
            hass, manager.async_poll_overview, timedelta(seconds=OVERVIEW_POLL_SECONDS)
        )
    )
    entry.async_on_unload(
        async_track_time_interval(
            hass, manager.async_poll_drives, timedelta(seconds=DRIVES_POLL_SECONDS)
        )
    )
    entry.async_on_unload(
        async_track_time_interval(
            hass, manager.async_poll_live, timedelta(seconds=LIVE_WATCH_POLL_SECONDS)
        )
    )
    entry.async_on_unload(async_track_time_change(hass, manager.async_purge, hour=3, minute=29, second=0))
    entry.async_on_unload(entry.add_update_listener(_options_updated))
    entry.async_on_unload(manager.async_shutdown)
    return True


async def _options_updated(hass: HomeAssistant, entry: WheelzConfigEntry) -> None:
    await entry.runtime_data.async_purge()


async def async_unload_entry(hass: HomeAssistant, entry: WheelzConfigEntry) -> bool:
    return True
