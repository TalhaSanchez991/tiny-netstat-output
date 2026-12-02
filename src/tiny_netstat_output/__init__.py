"""Public API for tiny-netstat-output.

Exports the parser entry points so callers can do::

    from tiny_netstat_output import parse_netstat_an, parse_netstat_rn

Only the two documented functions are re-exported; internal helpers stay
private to keep the surface small and to avoid accidental coupling.
"""

from .core import (
    Connection,
    NetstatParseError,
    Route,
    parse_netstat_an,
    parse_netstat_rn,
)

__all__ = [
    "Connection",
    "NetstatParseError",
    "Route",
    "parse_netstat_an",
    "parse_netstat_rn",
]
