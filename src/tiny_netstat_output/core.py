"""Parsers for the text output of ``netstat -an`` and ``netstat -rn``.

Design notes
------------

``netstat`` output is not a stable machine format. Different operating
systems emit different column layouts, sometimes with a header, sometimes
without, and the routing table is especially inconsistent. Rather than try
to model every variant, this module parses the two shapes that are by far
the most common in practice:

* Active connections (``netstat -an``): one record per line, whitespace
  separated, with a protocol token first, two queue counters, then local
  and foreign addresses, and a state token last. The middle tokens are
  local and foreign addresses. IPv6 addresses contain colons and are never
  split on those colons because we split on runs of whitespace.
* Routing table (``netstat -rn``): a header line beginning with
  ``Destination`` followed by data rows. Columns are separated by runs of
  whitespace. Lines that do not start with a destination-looking token are
  ignored so that banners and blank lines do not become records.

The parsers are deliberately forgiving about what they skip but strict
about what they accept: a malformed line raises :class:`NetstatParseError`
rather than being silently dropped, because a caller that asked for a
parse almost always wants to know that the input was not what they
thought. Header lines and blank lines are skipped without error.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Iterator, List, Optional, Sequence


class NetstatParseError(ValueError):
    """Raised when a line cannot be interpreted as a netstat record."""


@dataclass(frozen=True)
class Connection:
    """A single row from ``netstat -an``.

    ``protocol`` is the first token lower-cased (``tcp``, ``tcp6``, ``udp``,
    ``udp6``). ``local_address`` and ``foreign_address`` are the raw address
    tokens including any port suffix, e.g. ``127.0.0.1:5432`` or
    ``[::1]:5432``. ``state`` is the final token, upper-cased, or an empty
    string when the row has no state column (which is normal for UDP).
    """

    protocol: str
    local_address: str
    foreign_address: str
    state: str


@dataclass(frozen=True)
class Route:
    """A single row from ``netstat -rn``.

    ``destination``, ``gateway``, ``netmask``, ``flags``, ``interface`` and
    ``metric`` are the first six whitespace-separated fields after the
    header. ``metric`` is an ``int`` when it parses as one, otherwise the
    raw string is kept so that platforms that emit ``-`` or ``*`` are still
    representable.
    """

    destination: str
    gateway: str
    netmask: str
    flags: str
    interface: str
    metric: object


_AN_PROTOCOLS = {"tcp", "tcp4", "tcp6", "udp", "udp4", "udp6"}

_RN_HEADER_PREFIX = "destination"


def _split_ws(line: str) -> List[str]:
    """Split on runs of whitespace, dropping empty fields.

    ``str.split()`` with no argument does exactly this and is faster than a
    regex; the explicit wrapper exists only to document the intent.
    """
    return line.split()


def _parse_an_line(line: str) -> Optional[Connection]:
    """Parse one ``netstat -an`` line, or return ``None`` if it is a header."""
    stripped = line.strip()
    if not stripped:
        return None

    tokens = _split_ws(stripped)
    first = tokens[0].lower()

    # The canonical header begins with ``Proto``. Some systems prefix the
    # whole table with a banner line; we skip anything that does not start
    # with a known protocol token so banners do not become records.
    if first not in _AN_PROTOCOLS:
        return None

    if len(tokens) < 5:
        raise NetstatParseError(
            f"connection line has too few fields: {line!r}"
        )

    protocol = first
    # The two queue counters (Recv-Q and Send-Q) sit between the protocol
    # token and the local address. They are not part of the public record.
    local_address = tokens[3]
    foreign_address = tokens[4]

    # TCP rows carry a state; UDP rows conventionally do not. When a sixth
    # token is present we treat it as the state, otherwise state is empty.
    state = tokens[5].upper() if len(tokens) >= 6 else ""

    return Connection(
        protocol=protocol,
        local_address=local_address,
        foreign_address=foreign_address,
        state=state,
    )


def parse_netstat_an(text: str) -> List[Connection]:
    """Parse the text output of ``netstat -an`` into a list of connections.

    Lines that are blank or that do not begin with a recognised protocol
    token are skipped. A line that begins with a protocol token but has
    fewer than five fields raises :class:`NetstatParseError`.
    """
    if not isinstance(text, str):
        raise TypeError("text must be a str")

    result: List[Connection] = []
    for line in text.splitlines():
        conn = _parse_an_line(line)
        if conn is not None:
            result.append(conn)
    return result


def parse_netstat_rn(text: str) -> List[Route]:
    """Parse the text output of ``netstat -rn`` into a list of routes.

    Only lines that appear after a header line whose first token is
    ``Destination`` (case-insensitive) are considered. This means banners
    and blank lines before the table are ignored. A data line with fewer
    than six fields raises :class:`NetstatParseError` because the routing
    table is fixed-width in practice and a short row almost always means
    the input was truncated or is not a routing table at all.
    """
    if not isinstance(text, str):
        raise TypeError("text must be a str")

    result: List[Route] = []
    in_table = False

    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue

        tokens = _split_ws(stripped)
        first = tokens[0].lower()

        if not in_table:
            if first == _RN_HEADER_PREFIX:
                in_table = True
            # Anything before the header is a banner or a stray line; skip.
            continue

        if len(tokens) < 6:
            raise NetstatParseError(
                f"routing line has too few fields: {line!r}"
            )

        destination, gateway, netmask, flags, metric_raw = tokens[:5]
        interface = tokens[-1]

        # Metrics are usually integers but some platforms print ``-`` or a
        # decimal. Keep the raw string when it is not an int so callers can
        # decide what to do without losing information.
        try:
            metric: object = int(metric_raw)
        except ValueError:
            metric = metric_raw

        result.append(
            Route(
                destination=destination,
                gateway=gateway,
                netmask=netmask,
                flags=flags,
                interface=interface,
                metric=metric,
            )
        )

    return result
