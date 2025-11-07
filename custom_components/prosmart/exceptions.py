# ABOUTME: Custom exception types for Prosmart integration errors.
# ABOUTME: Defines authentication, connection, and device discovery failures.

"""Exceptions for Prosmart integration."""


class ProsmarterError(Exception):
    """Base exception for Prosmart integration."""


class AuthenticationError(ProsmarterError):
    """Authentication failed."""


class ProsmarterConnectionError(ProsmarterError):
    """Connection to Prosmart API failed."""


class DeviceNotFoundError(ProsmarterError):
    """Device not found."""
