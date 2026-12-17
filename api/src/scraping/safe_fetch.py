"""
Downloads pages from addresses chosen by strangers.

Only public internet addresses are allowed. Every host name is resolved once,
checked, and then connected to by that exact IP address, so a name can't pass
the check and then point somewhere private. Redirects go through the same steps.
"""

import ipaddress
import socket
import time
from urllib.parse import urljoin, urlsplit

import certifi
import urllib3

TIMEOUT_SECONDS = 20
MAX_REDIRECTS = 5
MAX_PAGE_BYTES = 3_000_000
ALLOWED_PORTS = {"http": 80, "https": 443}

# IPv6 ranges that carry an IPv4 address inside, which could be a private one
TRANSLATED_NETWORKS = [
    ipaddress.ip_network("64:ff9b::/96"),
    ipaddress.ip_network("64:ff9b:1::/48"),
    ipaddress.ip_network("2002::/16"),
    ipaddress.ip_network("2001::/32"),
]


class FetchError(Exception):
    """Base class for download problems"""


class BlockedAddressError(FetchError):
    """The address isn't a public website"""


class UnreachableError(FetchError):
    """The site could not be reached"""


class FetchTimeoutError(FetchError):
    """The site took too long"""


class TooLargeError(FetchError):
    """The page is bigger than MAX_PAGE_BYTES"""


class BadStatusError(FetchError):
    """The site answered with an error status"""

    def __init__(self, status):
        super().__init__(f"bad response from website {status}")
        self.status = status


def is_public_address(address: str) -> bool:
    ip = ipaddress.ip_address(address)
    if ip.version == 6:
        if ip.ipv4_mapped:
            ip = ip.ipv4_mapped
        elif any(ip in network for network in TRANSLATED_NETWORKS):
            return False
    return ip.is_global and not ip.is_multicast


def resolve_public_address(host: str, port: int) -> str:
    """Resolve a host, refusing it if any of its addresses is not public"""
    try:
        results = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except (OSError, UnicodeError) as e:
        raise UnreachableError("could not resolve host") from e

    addresses = [result[4][0] for result in results]
    if not addresses:
        raise UnreachableError("could not resolve host")
    if not all(is_public_address(address) for address in addresses):
        raise BlockedAddressError("address is not public")

    # Prefer IPv4, since not every server has an IPv6 route
    return next((a for a in addresses if ":" not in a), addresses[0])


def open_url(url: str, headers: dict[str, str], timeout: urllib3.Timeout):
    """Send one GET request. Returns the pool and the unread response."""
    try:
        parts = urlsplit(url)
        host, port = parts.hostname, parts.port
    except ValueError as e:
        raise BlockedAddressError("malformed address") from e

    if parts.scheme not in ALLOWED_PORTS or not host:
        raise BlockedAddressError("address is not a website")
    default_port = ALLOWED_PORTS[parts.scheme]
    if port not in (None, default_port) or parts.username is not None:
        raise BlockedAddressError("address is not a website")

    try:
        host = host.encode("idna").decode("ascii")
    except UnicodeError as e:
        raise BlockedAddressError("malformed address") from e
    address = resolve_public_address(host, default_port)

    options = {"timeout": timeout, "retries": False, "maxsize": 1}
    if parts.scheme == "https":
        pool = urllib3.HTTPSConnectionPool(
            address,
            default_port,
            server_hostname=host,
            assert_hostname=host,
            cert_reqs="CERT_REQUIRED",
            ca_certs=certifi.where(),
            **options,
        )
    else:
        pool = urllib3.HTTPConnectionPool(address, default_port, **options)

    target = urllib3.util.parse_url(url)
    try:
        response = pool.request(
            "GET",
            target.request_uri,
            headers={**headers, "Host": host},
            redirect=False,
            preload_content=False,
        )
    except BaseException:
        pool.close()
        raise
    return pool, response


def safe_get(url: str, headers: dict[str, str]) -> tuple[bytes, str, str]:
    """
    Download a page from the public internet.
    Returns the body, its content type, and the final address after redirects.
    """
    deadline = time.monotonic() + TIMEOUT_SECONDS

    try:
        for _ in range(MAX_REDIRECTS + 1):
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise FetchTimeoutError("took too long")

            timeout = urllib3.Timeout(
                connect=min(5, remaining), read=min(10, remaining)
            )
            pool, response = open_url(url, headers, timeout)
            try:
                location = response.headers.get("Location")
                if response.status in (301, 302, 303, 307, 308) and location:
                    url = urljoin(url, location)
                    continue
                if response.status != 200:
                    raise BadStatusError(response.status)

                body = bytearray()
                for chunk in response.stream(16_384, decode_content=True):
                    body += chunk
                    if len(body) > MAX_PAGE_BYTES:
                        raise TooLargeError("response from website too large")
                    if time.monotonic() > deadline:
                        raise FetchTimeoutError("took too long")
                return bytes(body), response.headers.get("Content-Type", ""), url
            finally:
                response.close()
                pool.close()
    except urllib3.exceptions.TimeoutError as e:
        raise FetchTimeoutError("took too long") from e
    except urllib3.exceptions.HTTPError as e:
        raise UnreachableError("could not reach the site") from e

    raise UnreachableError("too many redirects")
