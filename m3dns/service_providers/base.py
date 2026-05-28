"""Abstract base class for DNS provider implementations."""

from abc import ABC, abstractmethod
from typing import TextIO, Union


class BaseDdnsService(ABC):
    """Base class that all DNS service providers must inherit from."""

    def __init__(
            self,
            domain: str,
            token_file: Union[str, TextIO],
    ):
        self._domain = domain
        self._token_file = token_file

    @abstractmethod
    def get_existed_records(self, subname: str, ver4: bool = True) -> dict:
        """Query existing DNS records for a subdomain.

        Args:
            subname: The record name (e.g. 'www').
            ver4: True for A record, False for AAAA record.

        Returns:
            Provider-specific response dict.
        """
        pass

    @abstractmethod
    def update_name_records(self, rr: str, ip: str, ver4: bool = True) -> None:
        """Sync DNS records so that exactly one record matches the given IP.

        Args:
            rr: The record name (e.g. 'www', '*', '@').
            ip: The IP address to set.
            ver4: True for A record, False for AAAA record.
        """
        pass
