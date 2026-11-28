"""SSRF protection utilities for research URL ingestion."""

import ipaddress
import socket
from collections.abc import Callable
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from app.core.errors import SSRFBlockedError

_TRACKING_PARAMS = {
    "utm_source",
    "utm_medium",
    "utm_campaign",
    "utm_term",
    "utm_content",
    "ref",
    "fbclid",
    "gclid",
}

ResolverFn = Callable[[str, int], list[str]]


def default_dns_resolver(hostname: str, port: int) -> list[str]:
    """Resolve hostname to unique IP addresses."""
    infos = socket.getaddrinfo(hostname, port, type=socket.SOCK_STREAM)
    ips: list[str] = []
    for info in infos:
        sockaddr = info[4]
        if sockaddr:
            ip = str(sockaddr[0])
            if ip not in ips:
                ips.append(ip)
    return ips


def _is_disallowed_ip(ip_str: str) -> bool:
    ip_obj = ipaddress.ip_address(ip_str)
    return bool(
        ip_obj.is_private
        or ip_obj.is_loopback
        or ip_obj.is_link_local
        or ip_obj.is_multicast
        or ip_obj.is_reserved
        or ip_obj.is_unspecified
    )


def normalize_url(raw_url: str) -> str:
    """Normalize URL for deduplication and caching."""
    parsed = urlparse(raw_url.strip())
    scheme = parsed.scheme.lower()
    netloc = parsed.netloc.lower()
    if (scheme == "http" and netloc.endswith(":80")) or (
        scheme == "https" and netloc.endswith(":443")
    ):
        netloc = netloc.rsplit(":", 1)[0]
    filtered_query = [
        (k, v) for k, v in parse_qsl(parsed.query, keep_blank_values=True) if k.lower() not in _TRACKING_PARAMS
    ]
    path = parsed.path.rstrip("/") or "/"
    return urlunparse((scheme, netloc, path, "", urlencode(filtered_query), ""))


def validate_public_url(
    raw_url: str,
    *,
    resolver: ResolverFn = default_dns_resolver,
) -> str:
    """Validate URL scheme, host, and resolved IP addresses against SSRF vectors."""
    cleaned = raw_url.strip()
    parsed = urlparse(cleaned)
    if parsed.scheme.lower() not in {"http", "https"}:
        raise SSRFBlockedError(f"Unsupported URL scheme: {parsed.scheme or 'none'}")
    if parsed.username or parsed.password:
        raise SSRFBlockedError("Credentials in URL are not allowed.")

    hostname = parsed.hostname
    if not hostname:
        raise SSRFBlockedError("URL must include a hostname.")

    lowered_host = hostname.lower()
    if lowered_host in {"localhost", "localhost.localdomain"} or lowered_host.endswith(".local"):
        raise SSRFBlockedError(f"Local hostname blocked: {hostname}")

    port = parsed.port or (443 if parsed.scheme.lower() == "https" else 80)

    # Check if hostname is already an IP literal
    try:
        ip_literal = ipaddress.ip_address(hostname)
    except ValueError:
        ip_literal = None

    if ip_literal is not None:
        if _is_disallowed_ip(str(ip_literal)):
            raise SSRFBlockedError(f"Disallowed IP target blocked: {hostname}")
        return cleaned

    try:
        resolved_ips = resolver(hostname, port)
    except OSError as exc:
        raise SSRFBlockedError(f"Could not resolve hostname: {hostname}") from exc

    if not resolved_ips:
        raise SSRFBlockedError(f"Hostname resolved to no addresses: {hostname}")

    for ip_str in resolved_ips:
        if _is_disallowed_ip(ip_str):
            raise SSRFBlockedError(f"Resolved private/reserved IP blocked for {hostname}.")

    return cleaned
