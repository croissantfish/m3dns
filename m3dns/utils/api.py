"""Public IP discovery using multiple external APIs via parallel curl processes."""

import logging
import multiprocessing as mp
import queue
import subprocess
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
    ip_version = 6 if is_v6 else 4
    ip_flag = '-6' if is_v6 else '-4'
    try:
        subproc = subprocess.run(
            ['curl', '--fail', '--silent', '--show-error', ip_flag, url],
            timeout=5,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        logging.warning('Failed to fetch IPv%d address from %s: %s', ip_version, url, exc)
        return ''

    if subproc.returncode != 0:
        error = subproc.stderr.decode(encoding='utf-8', errors='replace').strip()
        logging.warning(
            'Failed to fetch IPv%d address from %s: curl exited with code %d: %s',
            ip_version, url, subproc.returncode, error or 'no error output',
        )
        return ''

    myip = subproc.stdout.decode(encoding='utf-8', errors='replace').strip()
    try:
        ip_address = netaddr.IPAddress(myip)
    except netaddr.AddrFormatError:
        logging.warning('Invalid IPv%d response from %s: %r', ip_version, url, myip[:200])
        return ''
    if ip_address.version != ip_version:
        logging.warning('Expected an IPv%d address from %s, got %r', ip_version, url, myip[:200])
        return ''

    if is_v6:
        myip = ip_address.format(dialect=netaddr.ipv6_verbose)
    else:
        myip = str(ip_address)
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
    while True:
        try:
            ip2ret = shared_queue.get(timeout=0.1)
            break
        except queue.Empty:
            if not any(p.is_alive() for p in processes):
                try:
                    ip2ret = shared_queue.get(timeout=0.1)
                except queue.Empty:
                    pass
                break
    for p in processes:
        if p.is_alive():
            p.terminate()
    for p in processes:
        p.join()
    shared_queue.close()
    shared_queue.join_thread()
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
