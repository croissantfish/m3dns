"""Shared helpers for m3dns."""

from collections import namedtuple
from typing import List


def get_record_type(ver4: bool = True) -> str:
    """Return the DNS record type for the given IP version."""
    return 'A' if ver4 else 'AAAA'


NameAndMac = namedtuple(
    'NameAndMac',
    [
        'name',
        'mac',
    ]
)


def load_rr_mac(path: str) -> List[NameAndMac]:
    """Load rr-to-MAC mappings from a CSV file.

    Skips the header line and returns a list of NameAndMac tuples.

    Args:
        path: Path to the CSV file.

    Returns:
        List of NameAndMac namedtuples.
    """
    res = []
    with open(path, 'r') as f:
        for line in f.readlines()[1:]:
            if not line.strip():
                continue
            name, mac = line.split(',')
            res.append(NameAndMac(name, mac))
    return res
