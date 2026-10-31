class GnaniError(Exception):
    """Base exception for all Gnani operations."""

    pass


class GnaniAuthError(GnaniError):
    """Raised when authentication fails (401 / 403 or missing API key)."""

    pass


class GnaniTimeoutError(GnaniError):
    """Raised when request times out after retry."""

    pass


class GnaniServerError(GnaniError):
    """Raised when server returns 5xx error after retry."""

    pass


class GnaniClientError(GnaniError):
    """Raised when server returns 4xx client error (e.g. invalid parameters)."""

    pass


class GnaniBudgetExceededError(GnaniError):
    """Raised when credit cap, reserve limit, or daily cap is exceeded."""

    pass
