"""Trusted proxy-aware client IP extraction utilities."""

from __future__ import annotations

from collections.abc import Sequence
from ipaddress import IPv4Address, IPv6Address, ip_address, ip_network

from fastapi import Request

IPAddress = IPv4Address | IPv6Address


def _parse_ip(raw_value: str) -> IPAddress | None:
    """Parse an IP literal cleanly, returning None when invalid."""
    try:
        return ip_address(raw_value.strip())
    except ValueError:
        return None


def extract_client_ip(
    request: Request,
    trusted_proxies: Sequence[str] | None = None,
) -> str:
    """Resolve client IP without trusting X-Forwarded-For unless peer is a trusted proxy."""
    peer_host = request.client.host if request.client else None
    if not peer_host:
        return "unknown"

    trusted_nets = [ip_network(item, strict=False) for item in (trusted_proxies or ())]
    peer_ip = _parse_ip(peer_host)
    if peer_ip is None or not any(peer_ip in net for net in trusted_nets):
        return (str(peer_ip) if peer_ip is not None else peer_host.strip())[:45]

    xff_header = request.headers.get("x-forwarded-for")
    if not xff_header:
        return str(peer_ip)[:45]

    # Only trust X-Forwarded-For when the direct peer is an allowed reverse proxy; walk
    # right-to-left so attackers cannot spoof client IPs at the left side of the header.
    hops = [part.strip() for part in xff_header.split(",") if part.strip()]
    for raw_hop in reversed(hops):
        hop_ip = _parse_ip(raw_hop)
        if hop_ip is None:
            return str(peer_ip)[:45]
        if not any(hop_ip in net for net in trusted_nets):
            return str(hop_ip)[:45]

    return str(peer_ip)[:45]
