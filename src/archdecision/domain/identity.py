"""Reconciliação de identidade editorial (`document_id`) resiliente a trocas de URL e migrações 301.

Implementa ADR-0002 (padrão GOV.UK publishing-api: Document != Edition != Route).
Autor: José SEO Ayres (maciotaseo@gmail.com | https://maciota.com.br)
"""

from __future__ import annotations

import hashlib
from urllib.parse import urlparse


def _norm_url(url: str) -> str:
    parsed = urlparse((url or "").strip())
    path = parsed.path.rstrip("/") or "/"
    return f"{parsed.scheme.lower()}://{parsed.netloc.lower()}{path}"


def reconcile_document_id(
    url: str,
    canonical_url: str,
    content_hash: str,
    existing_by_url: dict[str, str] | None = None,
    existing_by_hash: dict[str, str] | None = None,
    redirect_target_by_url: dict[str, str] | None = None,
) -> str:
    """Resolve ou cria um `document_id` estável sem perder histórico em migrações.

    Ordem de precedência:
    1. URL já conhecida em snapshot anterior;
    2. URL canônica ou destino de redirect 301 já associado a um documento;
    3. Mesmo `content_hash` editorial (conteúdo movido para novo slug);
    4. Novo ID determinístico ancorado na URL canônica normalizada.
    """
    by_url = existing_by_url or {}
    by_hash = existing_by_hash or {}
    redirects = redirect_target_by_url or {}

    u_norm = _norm_url(url)
    c_norm = _norm_url(canonical_url or url)
    r_norm = _norm_url(redirects[url]) if url in redirects else ""

    for candidate in (u_norm, c_norm, r_norm):
        if candidate and candidate in by_url:
            return by_url[candidate]

    if content_hash and content_hash in by_hash:
        return by_hash[content_hash]

    anchor = r_norm or c_norm or u_norm
    return "doc_" + hashlib.sha1(anchor.encode("utf-8")).hexdigest()[:12]
