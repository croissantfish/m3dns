"""MAC address to EUI64 IPv6 identifier / address converter."""

import ipaddress
import re
from typing import Optional


def mac2eui64(mac: str, prefix: str = None) -> Optional[str]:
    """Convert a MAC address to an EUI64 identifier or full IPv6 address.

    Args:
        mac: MAC address string (supports colon, hyphen or dot separators).
        prefix: IPv6 network prefix (e.g. '2001:db8::/64').
                If None, returns only the 64-bit EUI64 identifier.

    Returns:
        Full IPv6 address when prefix is given, EUI64 identifier when prefix
        is None, or None if the prefix is invalid.
    """
    eui64 = re.sub(r'[.:-]', '', mac).lower()
    eui64 = eui64[0:6] + 'fffe' + eui64[6:]
    eui64 = hex(int(eui64[0:2], 16) ^ 2)[2:].zfill(2) + eui64[2:]

    if prefix is None:
        return ':'.join(re.findall(r'.{4}', eui64))
    else:
        try:
            net = ipaddress.ip_network(prefix, strict=False)
            euil = int('0x{0}'.format(eui64), 16)
            return str(net[euil])
        except:
            return
