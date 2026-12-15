"""Regras explícitas por finalidade (SEO vs UX) e detecção de contraindicações.

SEO: bloqueia por padrão destinos quebrados, redirecionados, noindex ou com canonical conflitante.
UX: não exclui automaticamente noindex (ex.: formulário de diagnóstico/checkout pode ser o melhor próximo passo).
Autor: José SEO Ayres (maciotaseo@gmail.com | https://maciota.com.br)
"""

from __future__ import annotations

from dataclasses import dataclass, field

from archdecision.schemas import EligibilityMode, PageRecord

ALLOWED_UX_NOINDEX_ROLES = {"conversion_form", "checkout", "demo_booking", "support_portal"}


@dataclass
class EligibilityResult:
    eligible: bool
    hard_blocks: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    canonical_ok: bool = True


def _normalize_url(u: str) -> str:
    return (u or "").strip().rstrip("/").lower()


def evaluate_eligibility(
    source_page: PageRecord,
    target_page: PageRecord,
    mode: EligibilityMode = "seo",
) -> EligibilityResult:
    hard_blocks: list[str] = []
    warnings: list[str] = []

    if _normalize_url(source_page.url) == _normalize_url(target_page.url):
        hard_blocks.append("Destino idêntico à página de origem (self-link).")

    status = target_page.http_status
    if status >= 400 or status < 200:
        hard_blocks.append(f"Destino indisponível (HTTP {status}).")
    elif 300 <= status < 400:
        hard_blocks.append(f"Destino redireciona (HTTP {status}); apontar para a URL final.")

    canonical_ok = (
        not target_page.canonical_url
        or _normalize_url(target_page.canonical_url) == _normalize_url(target_page.url)
    )

    if mode == "seo":
        if not canonical_ok:
            hard_blocks.append(
                f"Destino com canonical conflitante apontando para {target_page.canonical_url}."
            )
        if not target_page.indexable or "noindex" in target_page.meta_robots.lower():
            hard_blocks.append(
                "Destino não indexável (noindex) — inelegível por padrão no modo SEO."
            )
    else:
        # Modo UX: permite noindex se for destino legítimo de jornada/conversão
        if not canonical_ok:
            warnings.append(
                f"Destino aponta canonical para {target_page.canonical_url} (aceito apenas em UX; revisar)."
            )
        if not target_page.indexable or "noindex" in target_page.meta_robots.lower():
            if target_page.page_role in ALLOWED_UX_NOINDEX_ROLES:
                warnings.append(
                    f"Destino noindex permitido no modo UX por papel '{target_page.page_role}'."
                )
            else:
                hard_blocks.append(
                    f"Destino noindex fora dos papéis UX permitidos (papel='{target_page.page_role}')."
                )

    return EligibilityResult(
        eligible=len(hard_blocks) == 0,
        hard_blocks=hard_blocks,
        warnings=warnings,
        canonical_ok=canonical_ok,
    )
