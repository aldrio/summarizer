import socket
from unittest.mock import Mock

import pytest

from src.scraping import safe_fetch
from src.scraping.safe_fetch import BlockedAddressError, is_public_address, safe_get


def resolve_to(*addresses):
    return lambda host, port, **_: [(0, 0, 0, "", (a, port)) for a in addresses]


@pytest.mark.parametrize(
    "address",
    [
        "127.0.0.1",
        "10.0.0.1",
        "172.16.0.1",
        "192.168.1.1",
        "169.254.169.254",
        "100.64.0.1",
        "0.0.0.0",
        "224.0.0.1",
        "::1",
        "::",
        "fe80::1",
        "fd00::1",
        "ff02::1",
        "::ffff:127.0.0.1",
        "64:ff9b::7f00:1",
        "2002:7f00:1::",
    ],
)
def test_private_addresses_are_not_public(address):
    assert not is_public_address(address)


@pytest.mark.parametrize("address", ["93.184.215.14", "2606:4700::6810:84e5"])
def test_public_addresses(address):
    assert is_public_address(address)


@pytest.mark.parametrize(
    "url",
    [
        "https://localhost/",
        "https://127.0.0.1/",
        "https://2130706433/",
        "https://0x7f.1/",
        "https://[::1]/",
        "https://example.com:8000/",
        "https://user@example.com/",
        "https://[broken/",
        "file:///etc/passwd",
        "ftp://example.com/",
    ],
)
def test_internal_and_odd_urls_are_blocked(url):
    with pytest.raises(BlockedAddressError):
        safe_get(url, {})


def test_host_with_any_private_address_is_blocked(monkeypatch):
    monkeypatch.setattr(socket, "getaddrinfo", resolve_to("93.184.215.14", "10.0.0.1"))
    with pytest.raises(BlockedAddressError):
        safe_get("https://example.com/", {})


def test_redirect_to_internal_address_is_blocked(monkeypatch):
    real_open_url = safe_fetch.open_url
    redirect = Mock(status=302, headers={"Location": "http://169.254.169.254/"})

    def open_url(url, headers, timeout):
        if url == "https://example.com/":
            return Mock(), redirect
        return real_open_url(url, headers, timeout)

    monkeypatch.setattr(safe_fetch, "open_url", open_url)
    with pytest.raises(BlockedAddressError):
        safe_get("https://example.com/", {})


def test_connects_to_the_address_that_was_checked(monkeypatch):
    monkeypatch.setattr(socket, "getaddrinfo", resolve_to("93.184.215.14"))
    pool = Mock()
    make_pool = Mock(return_value=pool)
    monkeypatch.setattr(safe_fetch.urllib3, "HTTPSConnectionPool", make_pool)

    safe_fetch.open_url("https://example.com/a?b=c", {}, None)

    assert make_pool.call_args.args[0] == "93.184.215.14"
    assert make_pool.call_args.kwargs["server_hostname"] == "example.com"
    assert pool.request.call_args.args == ("GET", "/a?b=c")
    assert pool.request.call_args.kwargs["headers"]["Host"] == "example.com"
