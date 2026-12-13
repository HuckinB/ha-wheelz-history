"""Firebase refresh-token -> ID-token exchange for Wheelz.

Only talks to Google's public securetoken endpoint. Takes an aiohttp
ClientSession so it works both inside Home Assistant and in isolated tests.
"""
from __future__ import annotations

import time
from dataclasses import dataclass

from .const import SECURE_TOKEN_URL, TOKEN_REFRESH_MARGIN


class WheelzAuthError(Exception):
    """Raised when the refresh token is rejected or the exchange fails."""


@dataclass
class TokenState:
    id_token: str
    refresh_token: str
    expires_at: float  # epoch seconds

    @property
    def needs_refresh(self) -> bool:
        return time.time() >= (self.expires_at - TOKEN_REFRESH_MARGIN)


class WheelzAuth:
    """Keeps a fresh Firebase ID token, re-minting it from the refresh token."""

    def __init__(self, session, api_key: str, refresh_token: str) -> None:
        self._session = session
        self._api_key = api_key
        self._state: TokenState | None = None
        self._initial_refresh_token = refresh_token

    async def async_get_id_token(self) -> str:
        if self._state is None or self._state.needs_refresh:
            await self._async_refresh(
                self._state.refresh_token if self._state else self._initial_refresh_token
            )
        assert self._state is not None
        return self._state.id_token

    async def _async_refresh(self, refresh_token: str) -> None:
        url = f"{SECURE_TOKEN_URL}?key={self._api_key}"
        body = {"grant_type": "refresh_token", "refresh_token": refresh_token}
        async with self._session.post(url, data=body) as resp:
            payload = await resp.json()
            if resp.status != 200:
                message = (payload.get("error", {}) or {}).get("message", "unknown")
                raise WheelzAuthError(f"Firebase token refresh failed: {message}")

        expires_in = float(payload.get("expires_in", 3600))
        self._state = TokenState(
            id_token=payload["id_token"],
            # Firebase rotates the refresh token on every exchange; always
            # persist the new one, not the one we started with.
            refresh_token=payload["refresh_token"],
            expires_at=time.time() + expires_in,
        )

    @property
    def current_refresh_token(self) -> str | None:
        """The latest refresh token, to persist back into config entry data."""
        return self._state.refresh_token if self._state else None
