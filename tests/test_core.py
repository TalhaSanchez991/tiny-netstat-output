import unittest

from tiny_netstat_output import (
    Connection,
    NetstatParseError,
    Route,
    parse_netstat_an,
    parse_netstat_rn,
)


class TestParseNetstatAn(unittest.TestCase):
    def test_empty_input(self):
        self.assertEqual(parse_netstat_an(""), [])

    def test_header_only(self):
        text = "Proto Recv-Q Send-Q Local Address Foreign Address State\n"
        self.assertEqual(parse_netstat_an(text), [])

    def test_tcp_row_with_state(self):
        text = (
            "Proto Recv-Q Send-Q Local Address           Foreign Address         State\n"
            "tcp        0      0 127.0.0.1:5432          0.0.0.0:*               LISTEN\n"
        )
        self.assertEqual(
            parse_netstat_an(text),
            [Connection(
                protocol="tcp",
                local_address="127.0.0.1:5432",
                foreign_address="0.0.0.0:*",
                state="LISTEN",
            )],
        )

    def test_udp_row_without_state(self):
        text = (
            "Proto Recv-Q Send-Q Local Address           Foreign Address         State\n"
            "udp        0      0 0.0.0.0:68              0.0.0.0:*\n"
        )
        self.assertEqual(
            parse_netstat_an(text),
            [Connection(
                protocol="udp",
                local_address="0.0.0.0:68",
                foreign_address="0.0.0.0:*",
                state="",
            )],
        )

    def test_ipv6_addresses_keep_colons(self):
        text = (
            "tcp6 0 0 [::1]:8080 [::1]:54321 ESTABLISHED\n"
        )
        self.assertEqual(
            parse_netstat_an(text),
            [Connection(
                protocol="tcp6",
                local_address="[::1]:8080",
                foreign_address="[::1]:54321",
                state="ESTABLISHED",
            )],
        )

    def test_banner_lines_are_skipped(self):
        text = (
            "Active Internet connections (including servers)\n"
            "Proto Recv-Q Send-Q Local Address           Foreign Address         State\n"
            "tcp        0      0 10.0.0.1:22             10.0.0.2:40000          ESTABLISHED\n"
        )
        self.assertEqual(
            parse_netstat_an(text),
            [Connection(
                protocol="tcp",
                local_address="10.0.0.1:22",
                foreign_address="10.0.0.2:40000",
                state="ESTABLISHED",
            )],
        )

    def test_short_connection_line_raises(self):
        with self.assertRaises(NetstatParseError):
            parse_netstat_an("tcp 0\n")

    def test_non_string_raises_type_error(self):
        with self.assertRaises(TypeError):
            parse_netstat_an(None)  # type: ignore[arg-type]


class TestParseNetstatRn(unittest.TestCase):
    def test_empty_input(self):
        self.assertEqual(parse_netstat_rn(""), [])

    def test_banner_before_header_is_skipped(self):
        text = (
            "Kernel IP routing table\n"
            "Destination     Gateway         Genmask         Flags Metric Ref    Use Iface\n"
        )
        self.assertEqual(parse_netstat_rn(text), [])

    def test_basic_route(self):
        text = (
            "Kernel IP routing table\n"
            "Destination     Gateway         Genmask         Flags Metric Ref    Use Iface\n"
            "0.0.0.0         192.168.1.1     0.0.0.0         UG    100    0        0 eth0\n"
        )
        self.assertEqual(
            parse_netstat_rn(text),
            [Route(
                destination="0.0.0.0",
                gateway="192.168.1.1",
                netmask="0.0.0.0",
                flags="UG",
                interface="eth0",
                metric=100,
            )],
        )

    def test_non_integer_metric_is_kept_as_string(self):
        text = (
            "Destination     Gateway         Genmask         Flags Metric Ref    Use Iface\n"
            "192.168.1.0     0.0.0.0         255.255.255.0   U     -      0        0 eth0\n"
        )
        self.assertEqual(
            parse_netstat_rn(text),
            [Route(
                destination="192.168.1.0",
                gateway="0.0.0.0",
                netmask="255.255.255.0",
                flags="U",
                interface="eth0",
                metric="-",
            )],
        )

    def test_short_route_line_raises(self):
        text = (
            "Destination     Gateway         Genmask         Flags Metric Ref    Use Iface\n"
            "10.0.0.0        0.0.0.0         255.0.0.0       U\n"
        )
        with self.assertRaises(NetstatParseError):
            parse_netstat_rn(text)

    def test_non_string_raises_type_error(self):
        with self.assertRaises(TypeError):
            parse_netstat_rn(123)  # type: ignore[arg-type]


if __name__ == "__main__":
    unittest.main()
