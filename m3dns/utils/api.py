"""Public IP discovery using multiple external APIs via parallel curl processes."""

import multiprocessing as mp
import subprocess
import time
from typing import Optional
import netaddr


def _fetch_ip(url: str, is_v6: bool = False, result_queue: Optional[mp.Queue] = None) -> Optional[str]:
    """Fetch IP address from a single external API.

    Args:
        url: The API endpoint URL.
        is_v6: Whether to request an IPv6 address.
        result_queue: Optional multiprocessing queue to push the result into.

    Returns:
        The fetched IP string, or empty string on failure.
    """
    myip = ''
    try:
        ip_flag = '-6' if is_v6 else '-4'
        subproc = subprocess.run(
            ['curl', ip_flag, url],
            timeout=5,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        )
        myip = str(subproc.stdout, encoding='utf-8')
        if is_v6:
            myip = netaddr.IPAddress(myip).format(dialect=netaddr.ipv6_verbose)
    except Exception:
        pass
    if result_queue is not None:
        result_queue.put(myip)
    return myip


def ip_sb_v4(result_queue: Optional[mp.Queue] = None) -> Optional[str]:
    return _fetch_ip('https://api-ipv4.ip.sb/ip', is_v6=False, result_queue=result_queue)


def ip_sb_v6(result_queue: Optional[mp.Queue] = None) -> Optional[str]:
    return _fetch_ip('https://api-ipv6.ip.sb/ip', is_v6=True, result_queue=result_queue)


def ipify_v4(result_queue: Optional[mp.Queue] = None) -> Optional[str]:
    return _fetch_ip('https://api.ipify.org', is_v6=False, result_queue=result_queue)


def ipify_v6(result_queue: Optional[mp.Queue] = None) -> Optional[str]:
    return _fetch_ip('https://api6.ipify.org', is_v6=True, result_queue=result_queue)


def icanhazip_v4(result_queue: Optional[mp.Queue] = None) -> Optional[str]:
    return _fetch_ip('https://icanhazip.com', is_v6=False, result_queue=result_queue)


def icanhazip_v6(result_queue: Optional[mp.Queue] = None) -> Optional[str]:
    return _fetch_ip('https://ipv6.icanhazip.com', is_v6=True, result_queue=result_queue)


def ifconfig_co_v4(result_queue: Optional[mp.Queue] = None) -> Optional[str]:
    return _fetch_ip('https://ifconfig.co', is_v6=False, result_queue=result_queue)


def ifconfig_co_v6(result_queue: Optional[mp.Queue] = None) -> Optional[str]:
    return _fetch_ip('https://ifconfig.co', is_v6=True, result_queue=result_queue)


API_V4 = [ip_sb_v4, ipify_v4, icanhazip_v4, ifconfig_co_v4]
API_V6 = [ip_sb_v6, ipify_v6, icanhazip_v6, ifconfig_co_v6]


def get_public_ip_addr(vers: int = 4) -> str:
    """Query multiple APIs in parallel and return the first valid IP.

    Args:
        vers: IP version (4 or 6).

    Returns:
        The public IP address string, or empty string if all APIs fail.
    """
    if vers == 4:
        APIs = API_V4
    else:
        APIs = API_V6
    ip2ret = ''
    shared_queue = mp.Queue()
    processes = []
    for api in APIs:
        p = mp.Process(target=api, args=(shared_queue,))
        p.start()
        processes.append(p)
    while shared_queue.empty():
        time.sleep(0.1)
        if not any(p.is_alive() for p in processes):
            break
    if not shared_queue.empty():
        ip2ret = shared_queue.get()
    for p in processes:
        p.terminate()
    return ip2ret


def get_public_ip_addr_ver4() -> str:
    """Return the public IPv4 address."""
    return get_public_ip_addr(4)


def get_public_ip_addr_ver6() -> str:
    """Return the public IPv6 address."""
    return get_public_ip_addr(6)


__all__ = [
    'get_public_ip_addr_ver4',
    'get_public_ip_addr_ver6',
]
