"""A device's address as people type or paste it (#1014): http://192.168.1.5/, [fe80::1], 192.168.1.5:8080."""
from __future__ import annotations

import re

PORT_APART = "is given with a port: type the address alone (a port goes in its own field, where there is one)"


def tidy(text: str) -> str:
    """The bare address: without the http://, the / at the end and the brackets a browser shows it with."""
    host = re.sub(r"^[A-Za-z][A-Za-z0-9+.-]*://", "", text.strip()).removesuffix("/")
    return host[1:-1] if host.startswith("[") and host.endswith("]") else host


def with_port(host: str) -> bool:
    """host:502 or [fe80::1]:502. (More than one colon and no brackets: an IPv6 address.)"""
    return re.fullmatch(r"(\[.*\]|[^:]*):\d*", host) is not None


def impossible(host: str) -> bool:
    """No address or host name, in any alphabet, has these in it."""
    return re.search(r"[\s/\\?#@,;]", host) is not None
