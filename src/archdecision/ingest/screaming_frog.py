"""Ingestão de exports do Screaming Frog SEO Spider (fonte de dados + baseline).

Suporta cabeçalhos em inglês e português (UTF-8-SIG), preserva zonas DOM nos inlinks
e carrega baseline semântico (semantically_similar.csv) quando presente.
Autor: José SEO Ayres (maciotaseo@gmail.com | https://maciota.com.br)
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import pandas as pd

from archdecision.domain.identity import reconcile_document_id
from archdecision.domain.models import PresentationRole
from archdecision.ingest.html_snapshots import safe_read_html_text
from archdecision.ingest.sections import (
    compute_section_uid,
    compute_text_hash,
    extract_sections_from_html,
    infer_implicit_question,
    normalize_text,
)
from archdecision.schemas import LinkEdgeRecord, PageRecord, SectionRecord

VALID_PRESENTATION_ROLES: set[str] = {
    "topic_hub",
    "editorial_collection",
    "step_by_step_journey",
    "facet",
    "guide",
    "checklist",
    "case_study",
    "comparison",
    "pricing",
    "service",
    "support",
    "conversion_form",
    "glossary",
}


def _read_csv_flexible(path: Path) -> pd.DataFrame:
    return pd.read_csv(path, encoding="utf-8-sig", sep=None, engine="python")


def _pick_col(df: pd.DataFrame, candidates: list[str], default: str | None = None) -> str | None:
    lower_map = {c.strip().lower(): c for c in df.columns}
    for cand in candidates:
        if cand.lower() in lower_map:
            return lower_map[cand.lower()]
    return default


def _infer_template_and_role(url: str, title: str, meta_robots: str) -> tuple[str, str]:
    path = urlparse(url).path.lower()
    t = title.lower()
    if any(k in path for k in ("/orcamento", "/contato", "/agendar", "/checkout", "/solicitar")):
        return ("conversion_form", "conversion_form")
    if any(k in path for k in ("/preco", "/planos", "/quanto-custa", "/investimento")):
        return ("commercial_pricing", "pricing")
    if any(k in path for k in ("/servico", "/consultoria", "/auditoria-seo", "/solucoes")):
        return ("commercial_service", "service")
    if any(k in path for k in ("/case", "/estudo-de-caso", "/resultados", "/clientes")):
        return ("case_study", "case_study")
    if any(k in path for k in ("/checklist", "/modelo", "/template", "/ferramenta")):
        return ("editorial_checklist", "checklist")
    if any(k in path for k in ("/comparativo", "/vs-", "comparacao")) or " vs " in t:
        return ("editorial_comparison", "comparison")
    if any(k in path for k in ("/suporte", "/ajuda", "/troubleshooting", "/erro-", "/faq")):
        return ("support_doc", "support")
    if any(k in path for k in ("/guia", "/blog", "/artigo", "/como-")):
        return ("editorial_guide", "guide")
    if "noindex" in meta_robots.lower():
        return ("utility_noindex", "conversion_form")
    return ("generic", "guide")


def ingest_screaming_frog_export(
    snapshot_id: str,
    raw_dir: str | Path,
) -> tuple[list[PageRecord], list[SectionRecord], list[LinkEdgeRecord], pd.DataFrame]:
    """Lê arquivos de exportação do Screaming Frog a partir de um diretório de snapshot.

    Arquivos suportados em `raw_dir`:
    - `internal_html.csv` (obrigatório)
    - `all_inlinks.csv` (opcional, recomendado)
    - `semantically_similar.csv` (opcional, baseline do Screaming Frog)
    - `html_snapshots/*.html` + `html_manifest.json` (opcional, para extração fiel de seções)
    - `business_metadata.csv` (opcional, camada 4: oferta, margem/valor lead, provas, autoria)
    """
    rdir = Path(raw_dir)
    internal_path = rdir / "internal_html.csv"
    if not internal_path.exists():
        raise FileNotFoundError(f"Arquivo obrigatório não encontrado: {internal_path}")

    internal_df = _read_csv_flexible(internal_path)
    col_url = _pick_col(internal_df, ["Address", "URL", "Endereço"])
    col_status = _pick_col(internal_df, ["Status Code", "Código de status", "http_status"])
    col_indexable = _pick_col(internal_df, ["Indexability", "Indexabilidade", "indexable"])
    col_robots = _pick_col(internal_df, ["Meta Robots 1", "Meta Robots", "meta_robots"])
    col_canonical = _pick_col(internal_df, ["Canonical Link Element 1", "Canonical", "canonical_url"])
    col_title = _pick_col(internal_df, ["Title 1", "Title", "Título 1"])
    col_h1 = _pick_col(internal_df, ["H1-1", "H1", "h1"])
    col_depth = _pick_col(internal_df, ["Crawl Depth", "Profundidade de rastreamento", "click_depth"])
    col_inlinks = _pick_col(internal_df, ["Unique Inlinks", "Inlinks", "inlinks_count"])
    col_outlinks = _pick_col(internal_df, ["Unique Outlinks", "Outlinks", "outlinks_count"])
    col_words = _pick_col(internal_df, ["Word Count", "Contagem de palavras", "word_count"])
    col_cluster = _pick_col(internal_df, ["Cluster", "cluster_id", "Segment"])
    col_template = _pick_col(internal_df, ["Template", "template"])
    col_role = _pick_col(internal_df, ["Page Role", "page_role"])
    col_text = _pick_col(internal_df, ["Editorial Text", "Main Content", "editorial_text"])

    if not col_url:
        raise ValueError("Coluna de URL ('Address' ou 'URL') ausente em internal_html.csv")

    # Metadados comerciais/editoriais opcionais (camada 4)
    biz_map: dict[str, dict[str, Any]] = {}
    biz_path = rdir / "business_metadata.csv"
    if biz_path.exists():
        biz_df = _read_csv_flexible(biz_path)
        for rec in biz_df.fillna("").to_dict(orient="records"):
            biz_map[str(rec.get("url", "")).strip()] = rec

    # Manifest de HTML snapshots opcionais (com fallback normalizado http/https e sem www/trailing slash)
    def _norm_manifest_key(raw_u: str) -> str:
        from urllib.parse import urlparse

        p = urlparse((raw_u or "").strip())
        host = (p.netloc or "").lower().removeprefix("www.")
        path = (p.path or "/").rstrip("/") or "/"
        return f"{host}{path}"

    html_manifest: dict[str, str] = {}
    html_manifest_norm: dict[str, str] = {}
    manifest_path = rdir / "html_manifest.json"
    if manifest_path.exists():
        html_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        for m_url, m_rel in html_manifest.items():
            html_manifest_norm.setdefault(_norm_manifest_key(m_url), m_rel)

    pages: list[PageRecord] = []
    sections: list[SectionRecord] = []
    edges_from_html: list[LinkEdgeRecord] = []

    for rec in internal_df.fillna("").to_dict(orient="records"):
        url = str(rec[col_url]).strip()
        if not url:
            continue
        status = int(float(rec[col_status])) if col_status and str(rec[col_status]).strip() != "" else 200
        robots = str(rec[col_robots]).strip() if col_robots else "index,follow"
        if col_indexable:
            raw_idx = str(rec[col_indexable]).strip().lower()
            indexable = raw_idx in {"indexable", "indexável", "true", "1", "yes"}
        else:
            indexable = (status == 200) and ("noindex" not in robots.lower())
        canonical = str(rec[col_canonical]).strip() if col_canonical and str(rec[col_canonical]).strip() else url
        title = normalize_text(str(rec[col_title])) if col_title else ""
        h1 = normalize_text(str(rec[col_h1])) if col_h1 else ""
        depth = int(float(rec[col_depth])) if col_depth and str(rec[col_depth]).strip() != "" else 0
        inlinks = int(float(rec[col_inlinks])) if col_inlinks and str(rec[col_inlinks]).strip() != "" else 0
        outlinks = int(float(rec[col_outlinks])) if col_outlinks and str(rec[col_outlinks]).strip() != "" else 0
        words = int(float(rec[col_words])) if col_words and str(rec[col_words]).strip() != "" else 0

        inferred_tpl, inferred_role = _infer_template_and_role(url, title, robots)
        template = str(rec[col_template]).strip() if col_template and str(rec[col_template]).strip() else inferred_tpl
        page_role = str(rec[col_role]).strip() if col_role and str(rec[col_role]).strip() else inferred_role
        cluster_id = str(rec[col_cluster]).strip() if col_cluster and str(rec[col_cluster]).strip() else "unclustered"
        editorial_text = normalize_text(str(rec[col_text])) if col_text else ""

        # Se houver snapshot HTML, extrai seções reais preservando heading_path e links por zona DOM
        snap_rel = html_manifest.get(url) or html_manifest_norm.get(_norm_manifest_key(url))
        if snap_rel:
            html_file = rdir / snap_rel
            try:
                html_text = safe_read_html_text(html_file)
            except OSError:
                html_text = ""
            if html_text:
                html_title, html_h1, page_sections, page_edges = extract_sections_from_html(
                    snapshot_id=snapshot_id,
                    url=url,
                    html=html_text,
                )
                title = title or html_title
                h1 = h1 or html_h1
                sections.extend(page_sections)
                edges_from_html.extend(page_edges)
                if not editorial_text:
                    editorial_text = " ".join(s.text_content for s in page_sections)
                if words == 0:
                    words = len(editorial_text.split())
        elif editorial_text:
            # Fallback quando não há HTML bruto mas existe texto extraído por custom extraction do Spider
            paragraphs = [normalize_text(p) for p in editorial_text.split("\n") if len(normalize_text(p)) >= 45]
            if not paragraphs:
                paragraphs = [editorial_text]
            for idx, para in enumerate(paragraphs):
                h_path = h1 or title or url
                sections.append(
                    SectionRecord(
                        snapshot_id=snapshot_id,
                        section_uid=compute_section_uid(url, f"{h_path}#{idx}", para),
                        url=url,
                        dom_zone="Content",
                        heading_path=h_path,
                        section_index=idx,
                        text_content=para,
                        text_hash=compute_text_hash(para),
                        implicit_question=infer_implicit_question(h_path, para),
                    )
                )

        biz = biz_map.get(url, {})
        c_hash = compute_text_hash(f"{title} {h1} {editorial_text}")
        doc_id = reconcile_document_id(
            url=url,
            canonical_url=canonical,
            content_hash=c_hash,
        )
        pres_role: PresentationRole = (
            page_role if page_role in VALID_PRESENTATION_ROLES else "guide"  # type: ignore[assignment]
        )
        pages.append(
            PageRecord(
                snapshot_id=snapshot_id,
                document_id=doc_id,
                url=url,
                canonical_url=canonical,
                http_status=status,
                indexable=indexable,
                meta_robots=robots,
                title=title,
                h1=h1,
                template=template,
                page_role=page_role,
                presentation_role=pres_role,
                cluster_id=cluster_id,
                click_depth=depth,
                inlinks_count=inlinks,
                outlinks_count=outlinks,
                word_count=words,
                content_hash=c_hash,
                editorial_text=editorial_text,
                offer_name=str(biz.get("offer_name", "")),
                segment=str(biz.get("segment", "b2b") or "b2b"),
                lead_value_brl=float(biz["lead_value_brl"]) if str(biz.get("lead_value_brl", "")).strip() else 0.0,
                proof_inventory_count=int(float(biz["proof_inventory_count"]))
                if str(biz.get("proof_inventory_count", "")).strip()
                else 0,
                author_name=str(biz.get("author_name", "")),
                author_credential=str(biz.get("author_credential", "")),
                last_reviewed_at=str(biz.get("last_reviewed_at", "")),
            )
        )

    # Inlinks do Screaming Frog têm precedência para o grafo completo (inclui status e Link Position)
    edges: list[LinkEdgeRecord] = []
    inlinks_path = rdir / "all_inlinks.csv"
    if inlinks_path.exists():
        inlinks_df = _read_csv_flexible(inlinks_path)
        c_src = _pick_col(inlinks_df, ["Source", "Origem", "source_url"])
        c_tgt = _pick_col(inlinks_df, ["Destination", "Destino", "target_url"])
        c_anc = _pick_col(inlinks_df, ["Anchor", "Texto âncora", "anchor_text"])
        c_pos = _pick_col(inlinks_df, ["Link Position", "Posição do link", "dom_zone"])
        c_type = _pick_col(inlinks_df, ["Type", "Tipo", "link_type"])
        c_st = _pick_col(inlinks_df, ["Status Code", "Código de status", "target_http_status"])
        c_follow = _pick_col(inlinks_df, ["Follow", "is_follow"])

        if c_src and c_tgt:
            for rec in inlinks_df.fillna("").to_dict(orient="records"):
                src = str(rec[c_src]).strip()
                tgt = str(rec[c_tgt]).strip()
                if not src or not tgt:
                    continue
                st_val = int(float(rec[c_st])) if c_st and str(rec[c_st]).strip() != "" else 200
                follow_raw = str(rec[c_follow]).strip().lower() if c_follow else "true"
                edges.append(
                    LinkEdgeRecord(
                        snapshot_id=snapshot_id,
                        source_url=src,
                        target_url=tgt,
                        anchor_text=normalize_text(str(rec[c_anc])) if c_anc else "",
                        dom_zone=str(rec[c_pos]).strip() if c_pos and str(rec[c_pos]).strip() else "Content",
                        link_type=str(rec[c_type]).strip().lower() if c_type and str(rec[c_type]).strip() else "hyperlink",
                        target_http_status=st_val,
                        is_follow=follow_raw not in {"false", "0", "nofollow"},
                    )
                )
    else:
        edges = edges_from_html

    # Baseline semântico do Screaming Frog (quando exportado)
    sf_baseline_df = pd.DataFrame(columns=["source_url", "target_url", "similarity"])
    baseline_path = rdir / "semantically_similar.csv"
    if baseline_path.exists():
        bdf = _read_csv_flexible(baseline_path)
        b_src = _pick_col(bdf, ["Address", "Source", "source_url"])
        b_tgt = _pick_col(bdf, ["Closest Semantically Similar Address", "Target", "target_url"])
        b_sim = _pick_col(bdf, ["Semantic Similarity Score", "Similarity", "similarity"])
        if b_src and b_tgt and b_sim:
            sf_baseline_df = pd.DataFrame(
                {
                    "source_url": bdf[b_src].astype(str).str.strip(),
                    "target_url": bdf[b_tgt].astype(str).str.strip(),
                    "similarity": pd.to_numeric(bdf[b_sim], errors="coerce").fillna(0.0),
                }
            )

    return pages, sections, edges, sf_baseline_df
