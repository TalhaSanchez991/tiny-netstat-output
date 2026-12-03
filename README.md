# tiny-netstat-output

Parses the text output of `netstat -an` and `netstat -rn` into typed Python records.

## Usage

```python
from tiny_netstat_output import parse_netstat_an, parse_netstat_rn

an_text = """\
Proto Recv-Q Send-Q Local Address           Foreign Address         State
tcp        0      0 127.0.0.1:5432          0.0.0.0:*               LISTEN
udp        0      0 0.0.0.0:68              0.0.0.0:*
"""

for conn in parse_netstat_an(an_text):
    print(conn.protocol, conn.local_address, conn.foreign_address, conn.state)

rn_text = """\
Destination     Gateway         Genmask         Flags Metric Ref    Use Iface
0.0.0.0         192.168.1.1     0.0.0.0         UG    100    0        0 eth0
"""

for route in parse_netstat_rn(rn_text):
    print(route.destination, route.gateway, route.interface, route.metric)
```

## Why this exists

`netstat` is still the fastest way to inspect sockets on a machine that has it, but
its output is a human-readable table, not a machine format. Shelling out and
`awk`-ing the columns works until a hostname or an IPv6 address contains a colon,
or until a platform prints `-` where you expected an integer metric.

This library makes one deliberate trade-off: it parses the two table shapes that
are overwhelmingly common (one record per line, whitespace-separated) and
declines to guess at anything else. A line that looks like a connection but has
too few fields raises `NetstatParseError` instead of being silently dropped,
because a caller who asked for a parse usually wants to know the input was not
what they thought. Banner lines, blank lines, and headers are skipped without
error.

## The awkward edge

The routing table is the awkward one. `netstat -rn` only becomes a table after
a header line whose first token is `Destination`; anything before that header is
treated as a banner and ignored. If your platform labels the column differently,
`parse_netstat_rn` will return an empty list rather than inventing rows. That is
the intended behaviour: an empty list is honest about not having recognised the
table, and it is easy to detect.

## Exported names

- `parse_netstat_an(text: str) -> list[Connection]`
- `parse_netstat_rn(text: str) -> list[Route]`
- `NetstatParseError`
- `Connection` (frozen dataclass: `protocol`, `local_address`, `foreign_address`, `state`)
- `Route` (frozen dataclass: `destination`, `gateway`, `netmask`, `flags`, `interface`, `metric`)

`metric` is an `int` when the token parses as one, otherwise the raw string. UDP
rows from `netstat -an` have no state column in the usual output, so `state` is
the empty string for those.
