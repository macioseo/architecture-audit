"""Controles determinísticos de segurança (SSRF e CSV Formula Injection).

Implementa as salvaguardas definidas em docs/SECURITY_REVIEW.md.
Autor: José SEO Ayres (maciotaseo@gmail.com | https://maciota.com.br)
"""

from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urlparse

BLOCKED_HOSTNAMES = {"localhost", "localhost.localdomain", "ip6-localhost", "metadata.google.internal"}
BLOCKED_SUFFIXES = (".local", ".internal", ".localhost", ".lan", ".home", ".corp")
FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def _is_unsafe_ip(ip_str: str) -> bool:
    ip = ipaddress.ip_address(ip_str)
    return (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    )


def validate_safe_public_url(url: str, resolve_dns: bool = True) -> str:
    """Valida se uma URL é segura para requisições HTTP externas (anti-SSRF).

    Levanta ValueError para esquemas não-HTTP(S), hostnames internos ou IPs privados/loopback/metadata.
    """
    parsed = urlparse((url or "").strip())
    if parsed.scheme.lower() not in {"http", "https"}:
        raise ValueError(f"Esquema de URL não permitido para verificação ao vivo: '{parsed.scheme}'.")
    host = (parsed.hostname or "").strip().lower()
    if not host:
        raise ValueError("URL sem hostname válido.")
    if host in BLOCKED_HOSTNAMES or any(host.endswith(suf) for suf in BLOCKED_SUFFIXES):
        raise ValueError(f"Hostname bloqueado pela política anti-SSRF: '{host}'.")

    # Checa se o hostname já é um endereço IP literal
    try:
        if _is_unsafe_ip(host):
            raise ValueError(f"Endereço IP privado/interno bloqueado pela política anti-SSRF: '{host}'.")
        return url
    except ValueError as exc:
        if "anti-SSRF" in str(exc):
            raise

    if resolve_dns:
        try:
            infos = socket.getaddrinfo(host, parsed.port or (443 if parsed.scheme == "https" else 80))
        except socket.gaierror as exc:
            raise ValueError(f"Não foi possível resolver DNS para '{host}': {exc}") from exc
        for info in infos:
            ip_str = info[4][0]
            if _is_unsafe_ip(ip_str):
                raise ValueError(
                    f"Hostname '{host}' resolve para IP interno/privado bloqueado ({ip_str})."
                )
    return url


def sanitize_csv_cell(value: object) -> str:
    """Neutraliza CSV Formula Injection (Excel/Sheets) em valores exportados de crawls externos."""
    text = "" if value is None else str(value)
    if text and text[0] in FORMULA_PREFIXES:
        return "'" + text
    return text
