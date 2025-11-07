# ABOUTME: API client for Prosmart cloud service communication.
# ABOUTME: Handles HTTP authentication, device discovery, and Socket.IO state reading.

"""Prosmart API client."""
from __future__ import annotations

import asyncio
import logging
from typing import Any

import aiohttp
import socketio

from .const import (
    API_BASE_URL,
    API_DEVICES_ENDPOINT,
    API_LOGIN_ENDPOINT,
    API_CMD_ENDPOINT,
    SOCKET_NAMESPACE,
    WEBSOCKET_URL,
)
from .exceptions import AuthenticationError, DeviceNotFoundError, ProsmarterConnectionError

_LOGGER = logging.getLogger(__name__)


class ProsmarterAPI:
    """API client for Prosmart thermostats."""

    def __init__(self) -> None:
        """Initialize the API client."""
        self._access_token: str | None = None
        self._session: aiohttp.ClientSession | None = None

    @property
    def access_token(self) -> str | None:
        """Return the current access token."""
        return self._access_token

    async def _ensure_session(self) -> aiohttp.ClientSession:
        """Ensure aiohttp session exists."""
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession()
        return self._session

    async def close(self) -> None:
        """Close the API client session."""
        if self._session and not self._session.closed:
            await self._session.close()
            self._session = None

    async def login(self, email: str, password: str) -> dict[str, Any]:
        """
        Authenticate with Prosmart API.

        Args:
            email: User email address
            password: User password

        Returns:
            User information dictionary

        Raises:
            AuthenticationError: If credentials are invalid
            ProsmarterConnectionError: If unable to connect to API
        """
        session = await self._ensure_session()
        url = f"{API_BASE_URL}{API_LOGIN_ENDPOINT}"
        payload = {
            "email": email,
            "password": password,
            "lang_code": "en",
            "remember_user": False,
        }

        try:
            async with session.post(url, json=payload) as response:
                if response.status == 401:
                    raise AuthenticationError("Invalid email or password")

                if response.status != 200:
                    raise ProsmarterConnectionError(
                        f"API returned status {response.status}"
                    )

                data = await response.json()
                self._access_token = data.get("access_token")

                if not self._access_token:
                    raise AuthenticationError("No access token in response")

                return data.get("user", {})

        except aiohttp.ClientError as err:
            raise ProsmarterConnectionError(f"Failed to connect to API: {err}") from err

    async def get_devices(self) -> list[dict[str, Any]]:
        """
        Get list of devices associated with account.

        Returns:
            List of device dictionaries with metadata

        Raises:
            AuthenticationError: If not authenticated or token expired
            ProsmarterConnectionError: If unable to connect to API
        """
        if not self._access_token:
            raise AuthenticationError("Not authenticated - call login() first")

        session = await self._ensure_session()
        url = f"{API_BASE_URL}{API_DEVICES_ENDPOINT}"
        headers = {"Authorization": f"Bearer {self._access_token}"}

        try:
            async with session.get(url, headers=headers) as response:
                if response.status == 401:
                    raise AuthenticationError("Access token expired or invalid")

                if response.status != 200:
                    raise ProsmarterConnectionError(
                        f"API returned status {response.status}"
                    )

                data = await response.json()
                return data.get("devices", [])

        except aiohttp.ClientError as err:
            raise ProsmarterConnectionError(f"Failed to connect to API: {err}") from err

    async def get_device_state(self, serial_number: str) -> dict[str, Any]:
        """
        Get device state via Socket.IO connection.

        Args:
            serial_number: Device serial number

        Returns:
            Device state dictionary with readings and relay info

        Raises:
            DeviceNotFoundError: If device not found
            ProsmarterConnectionError: If unable to connect
            AuthenticationError: If token invalid
        """
        if not self._access_token:
            raise AuthenticationError("Not authenticated - call login() first")

        sio = socketio.AsyncClient()
        device_state = None
        state_event = asyncio.Event()

        @sio.on("connect", namespace=SOCKET_NAMESPACE)
        async def on_connect():
            """Handle Socket.IO connection."""
            _LOGGER.debug("Socket.IO connected to namespace")

        @sio.on("disconnect", namespace=SOCKET_NAMESPACE)
        async def on_disconnect():
            """Handle Socket.IO disconnection."""
            _LOGGER.debug("Socket.IO disconnected from namespace")

        @sio.on("*", namespace=SOCKET_NAMESPACE)
        async def catch_all(event_name, *args):
            """Catch all events for debugging."""
            _LOGGER.debug(f"Caught event '{event_name}' with args: {args}")

        @sio.event(namespace=SOCKET_NAMESPACE)
        async def event(data):
            """Handle device state events."""
            nonlocal device_state
            _LOGGER.debug(f"Received event: type={type(data)}, data={data}")

            # Look for full device state with base_info
            if isinstance(data, dict) and "serial_number" in data:
                _LOGGER.debug("Found full device state with base_info")
                device_state = data
                state_event.set()
            else:
                _LOGGER.debug(f"Skipping partial state: has_base_info={isinstance(data, dict) and 'base_info' in data}")

        try:
            # Connect to Socket.IO with authentication
            _LOGGER.debug(f"Connecting to {WEBSOCKET_URL} namespace {SOCKET_NAMESPACE}")
            await sio.connect(
                WEBSOCKET_URL,
                auth={"accessToken": self._access_token},
                transports=["websocket"],
                namespaces=[SOCKET_NAMESPACE],
            )

            # Subscribe to device
            _LOGGER.debug(f"Subscribing to device {serial_number}")
            await sio.emit(
                "subscribe",
                [serial_number],
                namespace=SOCKET_NAMESPACE,
            )
            _LOGGER.debug("Waiting for full device state with base_info...")

            # Wait for full device state (timeout after 30 seconds)
            try:
                await asyncio.wait_for(state_event.wait(), timeout=30.0)
            except asyncio.TimeoutError:
                raise ProsmarterConnectionError(
                    f"Timeout waiting for device {serial_number} state"
                )

            if device_state is None:
                raise DeviceNotFoundError(
                    f"Device {serial_number} not found or no state received"
                )

            return device_state

        except socketio.exceptions.ConnectionError as err:
            raise ProsmarterConnectionError(f"Socket.IO connection failed: {err}") from err

        finally:
            await sio.disconnect()

    async def send_command(
        self, device_id: int, command_data: dict[str, Any]
    ) -> dict[str, Any]:
        """
        Send command to device via REST API.

        Args:
            device_id: Device ID (not serial number)
            command_data: Command payload dictionary

        Returns:
            Response data dictionary

        Raises:
            AuthenticationError: If not authenticated or token expired
            ProsmarterConnectionError: If unable to connect to API
        """
        if not self._access_token:
            raise AuthenticationError("Not authenticated - call login() first")

        session = await self._ensure_session()
        url = f"{API_BASE_URL}{API_CMD_ENDPOINT.format(device_id=device_id)}"
        headers = {
            "Authorization": f"Bearer {self._access_token}",
            "Content-Type": "application/json",
        }

        try:
            async with session.post(
                url, json=command_data, headers=headers
            ) as response:
                if response.status == 401:
                    raise AuthenticationError("Access token expired or invalid")

                if response.status != 201:
                    raise ProsmarterConnectionError(
                        f"Command API returned status {response.status}"
                    )

                return await response.json()

        except aiohttp.ClientError as err:
            raise ProsmarterConnectionError(f"Failed to send command: {err}") from err
