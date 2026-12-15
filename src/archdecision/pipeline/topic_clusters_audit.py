"""Análise de Taxonomia, Categorias, Pilares e Topic Clusters (Site, Money Pages e Blog).

Autor: José SEO Ayres (maciotaseo@gmail.com | https://maciota.com.br)
"""

from __future__ import annotations

from collections import Counter, defaultdict
import re
from typing import Any
from urllib.parse import urlparse

from archdecision.schemas import InterventionRecord, LinkEdgeRecord, PageRecord

EDITORIAL_ZONES = {"content", "main", "article", "editorial"}
CMS_TAXONOMY_PREFIXES = ("/categoria/", "/category/", "/tag/", "/tags/", "/autor/", "/author/")
LANG_PREFIXES = ("/en/", "/es/", "/fr/", "/pt/", "/de/")
STOPWORDS = {
    "para", "como", "sobre", "entre", "mais", "menos", "muito", "pela", "pelo", "pelos", "pelas",
    "com", "sem", "uma", "umas", "uns", "que", "qual", "quais", "quando", "onde", "porque",
    "voce", "seu", "sua", "seus", "suas", "nos", "das", "dos", "nas", "aos", "esta", "este",
    "isso", "isto", "esse", "essa", "aqui", "guia", "artigo", "blog", "post", "page", "home",
    "the", "and", "for", "with", "from", "that", "this", "what", "how", "why", "your", "into",
    "about", "are", "you", "can", "will", "not", "all", "new", "act", "ato", "resolucao",
}


def _norm_url_key(url: str) -> str:
    p = urlparse((url or "").strip())
    host = (p.netloc or "").lower().removeprefix("www.")
    path = (p.path or "/").rstrip("/") or "/"
    return f"{host}{path}"


def _path_segments(url: str) -> list[str]:
    path = urlparse((url or "").strip()).path or "/"
    return [seg for seg in path.strip("/").split("/") if seg]


def _extract_topic_token(page: PageRecord) -> str:
    if page.cluster_id and page.cluster_id not in {"unclustered", "default", ""}:
        return page.cluster_id
    segs = [s for s in _path_segments(page.url) if f"/{s}/" not in LANG_PREFIXES]
    slug_text = " ".join(segs)
    raw_text = f"{slug_text} {page.h1} {page.title}".lower()
    tokens = re.findall(r"[a-z0-9]{4,}", raw_text)
    freq = Counter(t for t in tokens if t not in STOPWORDS and not t.isdigit())
    if not freq:
        return "geral"
    return freq.most_common(1)[0][0]


def analyze_site_taxonomy_and_clusters(
    pages: list[PageRecord],
    edges: list[LinkEdgeRecord],
    money_page_urls: list[str] | None = None,
    interventions: list[InterventionRecord] | None = None,
) -> dict[str, Any]:
    """Analisa taxonomia/categorias, pilares das Money Pages e topic clusters do blog."""
    http_200 = [p for p in pages if p.http_status == 200]
    total_200 = len(http_200)

    # 1. Site como um todo: diretórios, estrutura plana vs silos, taxonomia CMS e idiomas
    dir_counts: Counter[str] = Counter()
    root_flat_count = 0
    subdir_count = 0
    cms_tax_count = 0
    lang_counts: Counter[str] = Counter()

    for p in http_200:
        path = urlparse(p.url).path or "/"
        segs = _path_segments(p.url)
        if not segs:
            dir_counts["/"] += 1
        elif len(segs) == 1:
            root_flat_count += 1
            dir_counts["/ (raiz plana)"] += 1
        else:
            subdir_count += 1
            dir_counts[f"/{segs[0]}/"] += 1

        low_path = path.lower()
        if any(low_path.startswith(pref) for pref in CMS_TAXONOMY_PREFIXES):
            cms_tax_count += 1
        for lp in LANG_PREFIXES:
            if low_path.startswith(lp):
                lang_counts[lp.strip("/")] += 1
                break

    flat_ratio = round(root_flat_count / total_200, 4) if total_200 else 0.0
    site_ponderation: list[str] = []
    if flat_ratio >= 0.25:
        site_ponderation.append(
            f"Arquitetura plana na raiz: {root_flat_count} páginas ({flat_ratio:.0%}) vivem direto em /slug/ sem diretório-pai (/blog/ ou /servicos/), exigindo hubs e breadcrumbs fortes para formar silos."
        )
    else:
        site_ponderation.append(
            f"Estrutura majoritariamente hierárquica ({subdir_count}/{total_200} páginas em subdiretórios), favorecendo leitura de silos por diretório."
        )
    if cms_tax_count > 0:
        site_ponderation.append(
            f"Taxonomia de CMS: {cms_tax_count} URL(s) de arquivo (/categoria/, /autor/, /tag/). Transformar categorias estratégicas em Hubs Curados e avaliar noindex em arquivos de autor/tag sem demanda."
        )
    if lang_counts:
        top_lang = ", ".join(f"/{k}/ ({v})" for k, v in lang_counts.most_common(3))
        site_ponderation.append(
            f"Recorte multilíngue detectado ({top_lang}): manter clusters e links internos estritamente isolados por idioma com hreflang bidirecional."
        )

    # 2. Money Pages: pilares comerciais e suporte dos clusters
    mp_set = {_norm_url_key(u) for u in (money_page_urls or [])}
    if not mp_set:
        mp_set = {_norm_url_key(p.url) for p in http_200 if p.page_role == "service" or p.presentation_role == "service"}

    ed_in_sources: dict[str, set[str]] = defaultdict(set)
    gl_in_count: dict[str, int] = defaultdict(int)
    for e in edges:
        if _norm_url_key(e.source_url) == _norm_url_key(e.target_url):
            continue
        t_key = _norm_url_key(e.target_url)
        if e.dom_zone.lower() in EDITORIAL_ZONES:
            ed_in_sources[t_key].add(_norm_url_key(e.source_url))
        else:
            gl_in_count[t_key] += 1

    int_inbound_by_mp: dict[str, list[InterventionRecord]] = defaultdict(list)
    for it in interventions or []:
        t_key = _norm_url_key(it.target_url)
        if t_key in mp_set:
            int_inbound_by_mp[t_key].append(it)

    mp_details: list[dict[str, Any]] = []
    for mp_key in sorted(mp_set):
        ed_cnt = len(ed_in_sources.get(mp_key, set()))
        gl_cnt = gl_in_count.get(mp_key, 0)
        inbound_ints = int_inbound_by_mp.get(mp_key, [])
        mp_details.append(
            {
                "url_key": mp_key,
                "editorial_inlinks": ed_cnt,
                "global_inlinks": gl_cnt,
                "contextual_opportunities": len(inbound_ints),
            }
        )

    money_ponderation = [
        "Consolidar cada Money Page como Pilar Comercial: receber links contextuais de hubs temáticos e artigos satélites, reduzindo dependência de menu/rodapé.",
        "Evitar âncoras genéricas ('saiba mais'); usar intenção comercial explícita nos links vindos dos guias e categorias relacionadas.",
    ]

    # 3. Blog / Conteúdo Editorial: Topic Clusters e Satélites
    editorial_pages = [
        p
        for p in http_200
        if _norm_url_key(p.url) not in mp_set
        and not any((urlparse(p.url).path or "/").lower().startswith(pref) for pref in CMS_TAXONOMY_PREFIXES)
        and p.presentation_role in {"guide", "editorial_collection", "topic_hub"}
    ]
    pt_editorial = [
        p for p in editorial_pages if not any((urlparse(p.url).path or "/").lower().startswith(lp) for lp in LANG_PREFIXES)
    ]
    target_editorial = pt_editorial if pt_editorial else editorial_pages

    # Mapeia quais páginas editoriais já linkam editorialmente para pelo menos uma Money Page
    pages_linking_to_mp: set[str] = set()
    for mp_key in mp_set:
        pages_linking_to_mp.update(ed_in_sources.get(mp_key, set()))

    cluster_buckets: dict[str, list[PageRecord]] = defaultdict(list)
    for p in target_editorial:
        topic = _extract_topic_token(p)
        cluster_buckets[topic].append(p)

    top_clusters: list[dict[str, Any]] = []
    total_satellites = len(target_editorial)
    total_disconnected = 0
    for topic, items in sorted(cluster_buckets.items(), key=lambda kv: len(kv[1]), reverse=True):
        linked = sum(1 for p in items if _norm_url_key(p.url) in pages_linking_to_mp)
        disconn = len(items) - linked
        total_disconnected += disconn
        if len(top_clusters) < 8:
            top_clusters.append(
                {
                    "cluster_topic": topic,
                    "pages_count": len(items),
                    "linking_to_money_pages": linked,
                    "disconnected_satellites": disconn,
                    "sample_url": items[0].url,
                }
            )

    disconn_ratio = round(total_disconnected / total_satellites, 4) if total_satellites else 0.0
    blog_ponderation = [
        f"{total_disconnected}/{total_satellites} conteúdos editoriais ({disconn_ratio:.0%}) são satélites desconectados sem link contextual para nenhuma Money Page.",
        "Criar/curar 1 Página-Pilar (Hub) por macrotema dominante ligando os artigos satélites entre si e direcionando intenção comercial às Money Pages.",
        "Revisar sobreposições em clusters extensos (ex.: múltiplos posts sobre o mesmo ato/norma) para diferenciar intenção ou consolidar.",
    ]

    return {
        "site_taxonomy": {
            "total_http_200": total_200,
            "root_flat_pages": root_flat_count,
            "subdirectory_pages": subdir_count,
            "cms_taxonomy_archives": cms_tax_count,
            "multilingual_counts": dict(lang_counts),
            "top_directories": [{"prefix": k, "count": v} for k, v in dir_counts.most_common(6)],
            "ponderation": site_ponderation,
        },
        "money_pages_clusters": {
            "total_money_pages": len(mp_details),
            "pages": mp_details,
            "ponderation": money_ponderation,
        },
        "blog_clusters": {
            "total_editorial_pages": total_satellites,
            "disconnected_satellites": total_disconnected,
            "disconnected_ratio": disconn_ratio,
            "top_clusters": top_clusters,
            "ponderation": blog_ponderation,
        },
    }
