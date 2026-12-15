"""Cenário piloto de Portal de Vagas em pt-BR (validação GOV.UK + SKOS + Facetas).

Demonstra o diagnóstico separado de:
- Conceito SKOS ('SEO Técnico')
- Hub publicado ('/vagas/seo-tecnico/', topic_hub)
- Facetas úteis para navegação que não justificam landing própria ('remoto', 'sênior', facet noindex)
- Coleção editorial ('/vagas/melhores-empresas-seo', editorial_collection)
- Jornada relacionada ('/jornadas/prepare-se-entrevista-internacional', step_by_step_journey)

Autor: José SEO Ayres (maciotaseo@gmail.com | https://maciota.com.br)
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import pandas as pd

from archdecision.domain.models import ConceptAssignment, TaxonomyConcept
from archdecision.ingest.sections import extract_sections_from_html
from archdecision.schemas import PageRecord

JOBS_DOMAIN = "vagas-tech-piloto.com.br"
JOBS_BASE_URL = f"https://{JOBS_DOMAIN}"


def _build_jobs_html(title: str, h1: str, sections: list[tuple[str, str]], nav_links: list[tuple[str, str]]) -> str:
    nav_html = "".join(f'<a href="{u}">{lbl}</a>' for u, lbl in nav_links)
    body_blocks = [f"<section><h2>{h}</h2><p>{p}</p></section>" for h, p in sections]
    footer_html = f'<footer><a href="{JOBS_BASE_URL}/alerta-vagas">Criar alerta de vagas</a></footer>'
    return (
        f"<!doctype html><html lang=\"pt-BR\"><head><meta charset=\"utf-8\">"
        f"<title>{title}</title></head><body>"
        f"<header><nav>{nav_html}</nav></header>"
        f"<main><article><h1>{h1}</h1>{''.join(body_blocks)}</article></main>"
        f"{footer_html}</body></html>"
    )


def generate_jobs_portal_dataset(raw_dir: str | Path) -> dict[str, Any]:
    rdir = Path(raw_dir)
    html_dir = rdir / "html_snapshots"
    html_dir.mkdir(parents=True, exist_ok=True)

    catalog = [
        {
            "slug": "/vagas/seo-tecnico",
            "title": "Vagas de SEO Técnico: oportunidades, faixa salarial e trilha",
            "h1": "Vagas de SEO Técnico",
            "template": "topic_hub",
            "page_role": "topic_hub",
            "cluster_id": "cluster_vagas_seo_tecnico",
            "status": 200,
            "indexable": True,
            "robots": "index,follow",
            "canonical": "",
            "depth": 1,
            "gsc": (34000, 2900, 2.8, "vagas seo tecnico|emprego seo tecnico remoto"),
            "ga4": (3200, 2400, 95, 420, 0.24),
            "biz": ("Recrutamento SEO Técnico", "b2b", 3500.0, 3, "Camila Mendes", "Tech Recruiter", "2026-11-20"),
            "sections": [
                (
                    "Preparação para processos seletivos internacionais",
                    "Muitas vagas de SEO técnico listadas para empresas globais exigem entrevistas técnicas em inglês sobre rastreamento, logs e Core Web Vitals. Antes de aplicar, siga a jornada passo a passo de preparação para entrevista internacional.",
                ),
                (
                    "Empresas que contratam times estruturados de SEO",
                    "Se você está comparando alternativas de cultura de engenharia e maturidade de produto, consulte nossa coleção editorial com as melhores empresas para trabalhar com SEO técnico no Brasil e exterior.",
                ),
            ],
        },
        {
            "slug": "/vagas/seo-tecnico-remoto",
            "title": "Vagas de SEO Técnico Remoto (Faceta de filtro)",
            "h1": "Vagas de SEO Técnico — Filtro Remoto",
            "template": "search_facet",
            "page_role": "facet",
            "cluster_id": "cluster_vagas_seo_tecnico",
            "status": 200,
            "indexable": False,
            "robots": "noindex,follow",
            "canonical": JOBS_BASE_URL + "/vagas/seo-tecnico",
            "depth": 2,
            "gsc": (0, 0, 0.0, ""),
            "ga4": (680, 520, 18, 90, 0.30),
            "biz": ("", "b2b", 0.0, 0, "", "", ""),
            "sections": [
                (
                    "Filtro de modalidade remota",
                    "Listagem filtrada de vagas de SEO técnico na modalidade remota sem conteúdo editorial próprio.",
                ),
            ],
        },
        {
            "slug": "/vagas/seo-tecnico-senior",
            "title": "Vagas de SEO Técnico Sênior (Faceta de filtro)",
            "h1": "Vagas de SEO Técnico — Filtro Sênior",
            "template": "search_facet",
            "page_role": "facet",
            "cluster_id": "cluster_vagas_seo_tecnico",
            "status": 200,
            "indexable": False,
            "robots": "noindex,follow",
            "canonical": JOBS_BASE_URL + "/vagas/seo-tecnico",
            "depth": 2,
            "gsc": (0, 0, 0.0, ""),
            "ga4": (540, 410, 14, 75, 0.32),
            "biz": ("", "b2b", 0.0, 0, "", "", ""),
            "sections": [
                (
                    "Filtro de senioridade sênior",
                    "Listagem filtrada de vagas de SEO técnico para nível sênior sem necessidade de landing page indexável própria.",
                ),
            ],
        },
        {
            "slug": "/vagas/melhores-empresas-seo",
            "title": "Melhores empresas para trabalhar com SEO técnico: coleção curada",
            "h1": "Coleção: melhores empresas para atuar em SEO técnico",
            "template": "editorial_collection",
            "page_role": "editorial_collection",
            "cluster_id": "cluster_vagas_seo_tecnico",
            "status": 200,
            "indexable": True,
            "robots": "index,follow",
            "canonical": "",
            "depth": 2,
            "gsc": (9200, 740, 3.6, "melhores empresas seo|onde trabalhar com seo tecnico"),
            "ga4": (890, 690, 22, 110, 0.25),
            "biz": ("Employer Branding Tech", "b2b", 4200.0, 2, "Camila Mendes", "Tech Recruiter", "2026-11-18"),
            "sections": [
                (
                    "Critérios editoriais da coleção curada",
                    "Comparamos alternativas de empresas com squads de engenharia dedicados a SEO, autonomia técnica, orçamento de experimentação e trilha de carreira.",
                ),
            ],
        },
        {
            "slug": "/jornadas/prepare-se-entrevista-internacional",
            "title": "Prepare-se para uma entrevista internacional de SEO Técnico",
            "h1": "Jornada: prepare-se para uma entrevista internacional de SEO Técnico",
            "template": "step_by_step_journey",
            "page_role": "step_by_step_journey",
            "cluster_id": "cluster_carreira_internacional",
            "status": 200,
            "indexable": True,
            "robots": "index,follow",
            "canonical": "",
            "depth": 2,
            "gsc": (14500, 1180, 3.1, "entrevista internacional seo|entrevista tecnica seo ingles"),
            "ga4": (1320, 1080, 41, 165, 0.21),
            "biz": ("Mentoria Carreira Global", "b2c", 2900.0, 4, "José SEO Ayres", "Especialista em SEO Técnico", "2026-11-22"),
            "sections": [
                (
                    "Passo 1: Casos documentados de migração e logs no portfólio",
                    "Recrutadores globais pedem evidência prática. Apresente resultados medidos com metodologia, amostra e limitações em um estudo de caso de contratação e portfólio técnico aprovado.",
                ),
                (
                    "Passo 2: Receber vagas compatíveis no seu e-mail",
                    "Quando concluir a preparação técnica e quiser se candidatar às vagas internacionais abertas, cadastre seu perfil no formulário de alerta de vagas.",
                ),
            ],
        },
        {
            "slug": "/cases/portfolio-seo-aprovado-europa",
            "title": "Estudo de caso: portfólio técnico que garantiu vaga de SEO na Europa",
            "h1": "Caso documentado: aprovação em vaga internacional de SEO Técnico",
            "template": "case_study",
            "page_role": "case_study",
            "cluster_id": "cluster_carreira_internacional",
            "status": 200,
            "indexable": True,
            "robots": "index,follow",
            "canonical": "",
            "depth": 3,
            "gsc": (3800, 310, 4.5, "case entrevista seo internacional|portfolio seo tecnico"),
            "ga4": (420, 350, 19, 60, 0.20),
            "biz": ("Mentoria Carreira Global", "b2c", 2900.0, 5, "José SEO Ayres", "Especialista em SEO Técnico", "2026-11-15"),
            "sections": [
                (
                    "Estrutura da prova técnica apresentada na entrevista",
                    "Mostramos metodologia, amostra real de logs analisados e métricas CrUX que comprovaram impacto na entrevista técnica internacional.",
                ),
            ],
        },
        {
            "slug": "/alerta-vagas",
            "title": "Cadastrar alerta personalizado de vagas de SEO Técnico",
            "h1": "Receba alertas de vagas de SEO Técnico",
            "template": "conversion_form",
            "page_role": "conversion_form",
            "cluster_id": "cluster_conversao",
            "status": 200,
            "indexable": False,
            "robots": "noindex,nofollow",
            "canonical": "",
            "depth": 2,
            "gsc": (0, 0, 0.0, ""),
            "ga4": (610, 510, 130, 20, 0.16),
            "biz": ("Alerta de Vagas", "b2c", 1800.0, 1, "Equipe Produto", "Portal de Vagas", "2026-11-24"),
            "sections": [
                (
                    "Formulário de alerta de vagas",
                    "Informe senioridade, modalidade remota e idioma para receber novas vagas de SEO técnico.",
                ),
            ],
        },
    ]

    nav_links = [
        (f"{JOBS_BASE_URL}/vagas/seo-tecnico", "Vagas SEO Técnico"),
        (f"{JOBS_BASE_URL}/vagas/seo-tecnico-remoto", "Remoto"),
        (f"{JOBS_BASE_URL}/vagas/seo-tecnico-senior", "Sênior"),
        (f"{JOBS_BASE_URL}/jornadas/prepare-se-entrevista-internacional", "Entrevista Internacional"),
    ]

    internal_rows, inlink_rows, biz_rows, gsc_rows, ga4_rows = [], [], [], [], []
    html_manifest: dict[str, str] = {}
    status_by_url = {f"{JOBS_BASE_URL}{c['slug']}": c["status"] for c in catalog}

    for idx, item in enumerate(catalog):
        url = f"{JOBS_BASE_URL}{item['slug']}"
        fname = f"jobs_{idx:02d}.html"
        html_content = _build_jobs_html(item["title"], item["h1"], item["sections"], nav_links)
        (html_dir / fname).write_text(html_content, encoding="utf-8")
        html_manifest[url] = f"html_snapshots/{fname}"

        _, _, extracted_secs, extracted_edges = extract_sections_from_html("jobs_v1", url, html_content)
        for edge in extracted_edges:
            inlink_rows.append(
                {
                    "Type": "Hyperlink",
                    "Source": edge.source_url,
                    "Destination": edge.target_url,
                    "Anchor": edge.anchor_text,
                    "Link Position": edge.dom_zone,
                    "Status Code": status_by_url.get(edge.target_url, 200),
                    "Follow": "true" if edge.is_follow else "false",
                }
            )
        internal_rows.append(
            {
                "Address": url,
                "Status Code": item["status"],
                "Indexability": "Indexable" if item["indexable"] else "Non-Indexable",
                "Meta Robots 1": item["robots"],
                "Canonical Link Element 1": item["canonical"] or url,
                "Title 1": item["title"],
                "H1-1": item["h1"],
                "Crawl Depth": item["depth"],
                "Unique Inlinks": 0,
                "Unique Outlinks": len(extracted_edges),
                "Word Count": sum(len(s.text_content.split()) for s in extracted_secs),
                "Cluster": item["cluster_id"],
                "Template": item["template"],
                "Page Role": item["page_role"],
            }
        )
        offer, seg, lead_val, proofs, author, cred, reviewed = item["biz"]
        biz_rows.append(
            {
                "url": url,
                "offer_name": offer,
                "segment": seg,
                "lead_value_brl": lead_val,
                "proof_inventory_count": proofs,
                "author_name": author,
                "author_credential": cred,
                "last_reviewed_at": reviewed,
            }
        )
        imp, clicks, pos, top_q = item["gsc"]
        gsc_rows.append({"landing_url": url, "impressions": imp, "clicks": clicks, "avg_position": pos, "top_queries": top_q})
        sess, eng, key_ev, iclicks, bounce = item["ga4"]
        ga4_rows.append(
            {
                "landing_url": url,
                "sessions": sess,
                "engaged_sessions": eng,
                "key_events": key_ev,
                "internal_link_clicks": iclicks,
                "bounce_rate": bounce,
            }
        )

    pd.DataFrame(internal_rows).to_csv(rdir / "internal_html.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(inlink_rows).to_csv(rdir / "all_inlinks.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(biz_rows).to_csv(rdir / "business_metadata.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(gsc_rows).to_csv(rdir / "gsc_pages.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(ga4_rows).to_csv(rdir / "ga4_landing_pages.csv", index=False, encoding="utf-8-sig")
    (rdir / "html_manifest.json").write_text(json.dumps(html_manifest, indent=2, ensure_ascii=False), encoding="utf-8")

    return {"raw_dir": str(rdir), "pages_count": len(internal_rows)}


def build_jobs_portal_taxonomy(pages: list[PageRecord]) -> tuple[list[TaxonomyConcept], list[ConceptAssignment]]:
    concepts = [
        TaxonomyConcept(
            concept_id="con_vagas_seo_tecnico",
            pref_label="SEO Técnico",
            alt_labels=["seo tecnico", "core web vitals", "rastreamento", "logs"],
            related_ids=["con_carreira_internacional"],
            editorial_owner="Camila Mendes",
            status="approved",
            hub_url=f"{JOBS_BASE_URL}/vagas/seo-tecnico",
        ),
        TaxonomyConcept(
            concept_id="con_carreira_internacional",
            pref_label="Carreira Internacional",
            alt_labels=["entrevista internacional", "vaga internacional", "europa"],
            related_ids=["con_vagas_seo_tecnico"],
            editorial_owner="José SEO Ayres",
            status="approved",
            hub_url=f"{JOBS_BASE_URL}/jornadas/prepare-se-entrevista-internacional",
        ),
    ]
    editorial_map = {
        f"{JOBS_BASE_URL}/vagas/seo-tecnico": "con_vagas_seo_tecnico",
        f"{JOBS_BASE_URL}/vagas/melhores-empresas-seo": "con_vagas_seo_tecnico",
        f"{JOBS_BASE_URL}/jornadas/prepare-se-entrevista-internacional": "con_carreira_internacional",
    }
    assignments: list[ConceptAssignment] = []
    for p in pages:
        cid = editorial_map.get(p.url)
        if not cid:
            continue
        aid = "asg_" + hashlib.sha1(f"{p.document_id}|{cid}|editorial".encode("utf-8")).hexdigest()[:12]
        assignments.append(
            ConceptAssignment(
                assignment_id=aid,
                document_id=p.document_id or p.url,
                url=p.url,
                concept_id=cid,
                source="editorial_approved",
                confidence=1.0,
                evidence_terms=["curadoria_editorial"],
                status="accepted",
            )
        )
    return concepts, assignments
