"""The errors Caudal raises, the same in embedded mode and with a server."""


class CaudalError(Exception):
    """Something went wrong; the message says what to do next."""


class InvalidInput(CaudalError, ValueError):
    """The call was wrong, such as an event with no dst or an intensity of 0."""


class Unreachable(CaudalError):
    """The Caudal server did not answer."""


class Unauthorized(CaudalError):
    """The Caudal server refused the API key."""
