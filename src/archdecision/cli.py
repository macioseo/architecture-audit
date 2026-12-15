"""CLI do ArchDecision — executa todo o ciclo do piloto ponta a ponta.

Comandos:
- seed-pilot        : gera site-piloto pt-BR (Screaming Frog + HTML + GSC/GA4 + 160+ rótulos) e roda ingestão + motor + benchmark
- ingest-sf         : ingere exports reais do Screaming Frog + GSC/GA4 em um novo snapshot
- run-engine        : gera fila revisável de intervenções no Ledger
- benchmark         : executa ablação offline (Screaming Frog baseline vs Lexical vs Dense vs Hybrid vs Hybrid+Rerank+Rules)
- export-llm-pack   : exporta lote JSONL de evidências para revisão com Gemini no Antigravity
- import-llm-pack   : importa anotações revisadas no Antigravity para o Ledger
- verify-html       : verifica publicação no HTML renderizado (arquivo local ou live)
- serve             : sobe a Web UI ergonômica de fila de revisão e rotulagem

Autor: José SEO Ayres (maciotaseo@gmail.com | https://maciota.com.br)
"""

from __future__ import annotations

import argparse
import json
import os
from datetime import datetime
from pathlib import Path

from archdecision.adapters.bigquery_export import export_bigquery_ndjson
from archdecision.adapters.browser_ux_audit import audit_template_samples_from_dir, sample_url_with_playwright
from archdecision.adapters.crux_client import load_crux_csv
from archdecision.adapters.html_semantics_schema import audit_html_snapshots_directory
from archdecision.decisions.antigravity_bridge import export_evidence_pack, import_llm_annotations
from archdecision.decisions.engine import DecisionEngine
from archdecision.domain.models import DetectedCluster, DocumentRecord
from archdecision.domain.taxonomy import suggest_concept_assignments
from archdecision.eval.ablation import run_ablation_benchmark
from archdecision.eval.model_benchmark import compare_embedding_models
from archdecision.ingest.behavior import join_gsc_ga4_at_url_period
from archdecision.ingest.html_snapshots import (
    build_html_manifest_from_dir,
    collect_priority_urls,
    fetch_html_snapshots,
)
from archdecision.ingest.navigation_flows import (
    cross_check_offered_vs_observed_paths,
    ingest_navigation_transitions,
)
from archdecision.ingest.jobs_portal_pilot import (
    JOBS_DOMAIN,
    build_jobs_portal_taxonomy,
    generate_jobs_portal_dataset,
)
from archdecision.ingest.pilot_generator import BASE_DOMAIN, build_pilot_taxonomy, generate_pilot_dataset
from archdecision.ingest.screaming_frog import ingest_screaming_frog_export
from archdecision.pipeline.audit_artifacts import build_architecture_map, export_audit_artifacts
from archdecision.pipeline.deliverables import export_deliverables_bundle
from archdecision.retrieval.embeddings import create_embedding_provider
from archdecision.retrieval.hybrid import HybridNextStepRetriever
from archdecision.retrieval.reranker import create_reranker
from archdecision.storage.analytical import AnalyticalStore
from archdecision.storage.ledger import GovernanceLedger
from archdecision.verify.experiment_guard import audit_experiment_split, propose_non_leaking_split
from archdecision.verify.html_checker import verify_intervention_in_html


DEFAULT_CLIENTS_BASE = Path(r"E:\Clientes\Neil Patel\Clientes")


def _default_paths(root: Path) -> tuple[Path, Path, Path]:
    return root / "data" / "raw", root / "data" / "processed", root / "data" / "ledger.sqlite"


def resolve_audit_workspace(
    root: Path,
    client: str | None = None,
    period: str | None = None,
    clients_base: str | None = None,
    audit_dir: str | None = None,
) -> tuple[Path, Path, Path, Path]:
    """Resolve (workspace_root, raw_root, proc_root, db_path) para piloto local ou pasta de cliente.

    Quando `--audit-dir` ou `--client` é informado, isola os dados em:
    `E:\\Clientes\\Neil Patel\\Clientes\\<nome de cliente>\\Arquitetura\\<ano-mes>\\`
    com subpastas `raw\\`, `processed\\` e `ledger.sqlite`.
    """
    if audit_dir:
        ws = Path(audit_dir).resolve()
        return ws, ws / "raw", ws / "processed", ws / "ledger.sqlite"

    if client:
        base = Path(
            clients_base
            or os.environ.get("ARCHDECISION_CLIENTS_DIR")
            or DEFAULT_CLIENTS_BASE
        )
        per = period or datetime.now().strftime("%Y-%m")
        ws = (base / client.strip() / "Arquitetura" / per.strip()).resolve()
        return ws, ws / "raw", ws / "processed", ws / "ledger.sqlite"

    raw_root, proc_root, db_path = _default_paths(root)
    return root, raw_root, proc_root, db_path


def init_audit_workspace(workspace_dir: Path, domain: str = "") -> dict[str, str]:
    """Cria a estrutura padronizada de pasta de auditoria do cliente/mês."""
    raw_dir = workspace_dir / "raw"
    html_dir = raw_dir / "html_snapshots"
    proc_dir = workspace_dir / "processed"
    artifacts_dir = proc_dir / "artifacts"
    deliverables_dir = proc_dir / "deliverables"
    for d in (raw_dir, html_dir, proc_dir, artifacts_dir, deliverables_dir):
        d.mkdir(parents=True, exist_ok=True)

    target_domain = domain or "exemplo.com.br"

    biz_tpl = raw_dir / "business_metadata_template.csv"
    if not biz_tpl.exists():
        biz_tpl.write_text(
            "url,offer_name,segment,lead_value_brl,proof_inventory_count,author_name,author_credential,last_reviewed_at\n"
            f"https://{target_domain}/servico-principal,Servico Principal,b2b,5000,3,Autor Especialista,Especialista SEO,2026-12-01\n",
            encoding="utf-8-sig",
        )

    manifest_tpl = raw_dir / "html_manifest_template.json"
    if not manifest_tpl.exists():
        manifest_tpl.write_text(
            json.dumps(
                {f"https://{target_domain}/": "html_snapshots/home.html"},
                indent=2,
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )

    manifest_file = raw_dir / "html_manifest.json"
    if not manifest_file.exists():
        manifest_file.write_text("{}\n", encoding="utf-8")

    money_pages_file = raw_dir / "money_pages.txt"
    if not money_pages_file.exists():
        money_pages_file.write_text(
            f"# Liste 1 URL de valor (Money Page) por linha para {target_domain}\n"
            f"https://{target_domain}/\n",
            encoding="utf-8",
        )

    intake_readme = workspace_dir / "README_ENTRADA.md"
    if not intake_readme.exists():
        intake_readme.write_text(
            f"# Pasta de Auditoria — {workspace_dir.parent.parent.name} ({workspace_dir.name})\n\n"
            f"- **Domínio:** `{target_domain}`\n"
            "- **Onde colocar os arquivos seminais:** dentro de `raw\\`\n"
            "  1. `internal_html.csv` (obrigatório — Screaming Frog Internal → HTML)\n"
            "  2. `all_inlinks.csv` (obrigatório — Screaming Frog Bulk Export → Links → All Inlinks)\n"
            "  3. `semantically_similar.csv` (opcional — baseline SF)\n"
            "  4. `gsc_pages.csv` (recomendado — Top 100 GSC ∪ Top 100 GA4 ∪ Money Pages)\n"
            "  5. `ga4_landing_pages.csv` (recomendado — mesma janela de datas)\n"
            "  6. `navigation_transitions.csv` (recomendado — GA4 Forma Livre ou BigQuery)\n"
            "  7. `business_metadata.csv` (opcional — copie e preencha `business_metadata_template.csv`)\n"
            "  8. `crux_metrics.csv` (opcional — CrUX 28d)\n"
            "  9. `html_snapshots\\*.html` + `html_manifest.json` (recomendado — rode `build-html-manifest` ou `fetch-htmls`)\n"
            "- **Money Pages:** liste em `raw\\money_pages.txt`.\n",
            encoding="utf-8",
        )

    return {
        "workspace_dir": str(workspace_dir),
        "raw_dir": str(raw_dir),
        "html_snapshots_dir": str(html_dir),
        "processed_dir": str(proc_dir),
        "artifacts_dir": str(artifacts_dir),
        "deliverables_dir": str(deliverables_dir),
        "business_metadata_template": str(biz_tpl),
        "html_manifest_template": str(manifest_tpl),
        "html_manifest": str(manifest_file),
        "money_pages_file": str(money_pages_file),
        "intake_readme": str(intake_readme),
    }


def run_seed_pilot(
    root: Path,
    snapshot_id: str = "pilot_v1",
    embedding_backend: str = "tfidf_svd",
    reranker_backend: str = "feature_next_step",
) -> dict:
    raw_root, proc_root, db_path = _default_paths(root)
    raw_dir = raw_root / snapshot_id
    gen_info = generate_pilot_dataset(raw_dir)

    pages, sections, edges, sf_df = ingest_screaming_frog_export(snapshot_id, raw_dir)
    behavior = join_gsc_ga4_at_url_period(
        site_domain=BASE_DOMAIN,
        gsc_csv_path=raw_dir / "gsc_pages.csv",
        ga4_csv_path=raw_dir / "ga4_landing_pages.csv",
        period_start="2026-11-01",
        period_end="2026-11-30",
    )

    store = AnalyticalStore(proc_root)
    store.save_snapshot_data(
        snapshot_id=snapshot_id,
        pages=pages,
        sections=sections,
        edges=edges,
        behavior=behavior,
        sf_baseline_df=sf_df,
    )

    emb_provider = create_embedding_provider(embedding_backend)
    reranker = create_reranker(reranker_backend)
    retriever = HybridNextStepRetriever(
        pages=pages,
        sections=sections,
        embedding_provider=emb_provider,
        reranker=reranker,
    )
    store.save_embeddings(
        snapshot_id=snapshot_id,
        model_slug=emb_provider.model_slug,
        granularity="page",
        keys=[p.url for p in pages],
        content_hashes=[p.content_hash for p in pages],
        vectors=retriever.page_vectors,
    )
    store.save_embeddings(
        snapshot_id=snapshot_id,
        model_slug=emb_provider.model_slug,
        granularity="section",
        keys=[s.section_uid for s in sections],
        content_hashes=[s.text_hash for s in sections],
        vectors=retriever.section_vectors,
    )

    ledger = GovernanceLedger(db_path)
    ledger.register_snapshot(
        snapshot_id=snapshot_id,
        site_domain=BASE_DOMAIN,
        source_system="pilot_synthetic_screaming_frog",
        extraction_version="v2.0",
        embedding_model_id=emb_provider.model_id,
        reranker_model_id=reranker.model_id,
        notes="Piloto pt-BR v0.2 com identidade GOV.UK, taxonomia SKOS, 7 campos padronizados e 2 artefatos de auditoria.",
    )
    docs = [
        DocumentRecord(
            document_id=p.document_id,
            site_domain=BASE_DOMAIN,
            canonical_url=p.canonical_url or p.url,
            current_url=p.url,
            presentation_role=p.presentation_role,
            first_seen_snapshot=snapshot_id,
            latest_snapshot=snapshot_id,
            latest_content_hash=p.content_hash,
            known_urls=[p.url],
        )
        for p in pages
        if p.http_status == 200 and p.document_id
    ]
    ledger.upsert_documents(docs)

    concepts, editorial_assignments = build_pilot_taxonomy(pages)
    suggested_assignments = suggest_concept_assignments(pages, concepts)
    ledger.upsert_taxonomy_concepts(concepts)
    ledger.upsert_concept_assignments(editorial_assignments)
    ledger.upsert_concept_assignments(suggested_assignments)

    labels_saved = ledger.upsert_labels(gen_info["labels"])

    sf_baseline = store.load_sf_baseline(snapshot_id)
    pilot_money_pages = [
        f"https://{BASE_DOMAIN}/servicos/migracao-seo-wordpress",
        f"https://{BASE_DOMAIN}/servicos/auditoria-seo-tecnica",
        f"https://{BASE_DOMAIN}/servicos/arquitetura-seo-conteudo",
        f"https://{BASE_DOMAIN}/quanto-custa-auditoria-seo",
    ]
    engine = DecisionEngine(
        snapshot_id=snapshot_id,
        site_domain=BASE_DOMAIN,
        pages=pages,
        sections=sections,
        edges=edges,
        behavior=behavior,
        retriever=retriever,
        sf_baseline=sf_baseline,
        money_page_urls=pilot_money_pages,
    )
    queue = engine.generate_queue(modes=("seo", "ux"))
    interventions_saved = ledger.upsert_interventions(queue)

    all_labels = ledger.list_labels(split="all", limit=1000)
    bench = run_ablation_benchmark(
        retriever=retriever,
        sections=sections,
        labels=all_labels,
        sf_baseline=sf_baseline,
        split="test",
        mode="seo",
    )
    bench_id = ledger.save_benchmark_run(snapshot_id, bench["labels_evaluated"], bench)

    three_maps = engine.audit_three_maps()
    (store.snapshot_dir(snapshot_id) / "three_maps_audit.json").write_text(
        json.dumps(three_maps, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    # Constrói clusters detectados separados da taxonomia controlada (ADR-0003)
    detected_clusters = [
        DetectedCluster(
            cluster_id=c["cluster_id"],
            label=c["cluster_id"].replace("cluster_", "").replace("_", " ").title(),
            member_urls=[u["url"] for u in c["published_urls"]],
            disagreement_notes=c["disagreements"],
        )
        for c in three_maps.get("clusters", [])
    ]

    html_schema_audit = audit_html_snapshots_directory(raw_dir)
    transitions = ingest_navigation_transitions(raw_dir / "navigation_transitions.csv", BASE_DOMAIN)
    nav_flow_audit = cross_check_offered_vs_observed_paths(pages, edges, transitions, BASE_DOMAIN)
    template_ux_audit = audit_template_samples_from_dir(raw_dir)
    crux_audit = load_crux_csv(raw_dir / "crux_metrics.csv")
    arch_map = build_architecture_map(
        snapshot_id=snapshot_id,
        site_domain=BASE_DOMAIN,
        pages=pages,
        edges=edges,
        behavior=behavior,
        three_maps=three_maps,
        concepts=concepts,
        editorial_assignments=editorial_assignments,
        suggested_assignments=suggested_assignments,
        detected_clusters=detected_clusters,
        html_schema_audit=html_schema_audit,
        navigation_flow_audit=nav_flow_audit,
        template_ux_audit=template_ux_audit,
        crux_audit=crux_audit,
        money_page_urls=pilot_money_pages,
    )
    artifact_paths = export_audit_artifacts(
        output_dir=store.snapshot_dir(snapshot_id) / "artifacts",
        arch_map=arch_map,
        interventions=queue,
    )
    deliverable_paths = export_deliverables_bundle(
        output_dir=store.snapshot_dir(snapshot_id) / "deliverables",
        arch_map=arch_map,
        interventions=queue,
    )

    split_proposal = propose_non_leaking_split(
        pages=pages,
        behavior_clicks_by_url={b.landing_url: b.gsc_clicks for b in behavior},
    )
    split_audit = audit_experiment_split(
        treatment_urls=set(split_proposal["treatment_urls"]),
        control_urls=set(split_proposal["control_urls"]),
        existing_edges=edges,
        planned_interventions=[i.model_dump() for i in queue],
    )
    (store.snapshot_dir(snapshot_id) / "experiment_split.json").write_text(
        json.dumps({"proposal": split_proposal, "audit": split_audit}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    return {
        "snapshot_id": snapshot_id,
        "pages": len(pages),
        "documents_registered": len(docs),
        "sections": len(sections),
        "edges": len(edges),
        "taxonomy_concepts": len(concepts),
        "taxonomy_disagreements": len(arch_map["taxonomy_vs_classification_vs_clusters"]["disagreements"]),
        "labels_saved": labels_saved,
        "interventions_generated": interventions_saved,
        "benchmark_run_id": bench_id,
        "benchmark_delta_vs_screaming_frog": bench["delta_vs_screaming_frog"],
        "experiment_clean": split_audit["is_clean_for_launch"],
        "audit_artifacts": artifact_paths,
        "deliverables": deliverable_paths,
    }


def run_jobs_pilot(
    root: Path,
    snapshot_id: str = "jobs_v1",
    embedding_backend: str = "tfidf_svd",
    reranker_backend: str = "feature_next_step",
) -> dict:
    raw_root, proc_root, db_path = _default_paths(root)
    raw_dir = raw_root / snapshot_id
    generate_jobs_portal_dataset(raw_dir)

    pages, sections, edges, sf_df = ingest_screaming_frog_export(snapshot_id, raw_dir)
    behavior = join_gsc_ga4_at_url_period(
        site_domain=JOBS_DOMAIN,
        gsc_csv_path=raw_dir / "gsc_pages.csv",
        ga4_csv_path=raw_dir / "ga4_landing_pages.csv",
        period_start="2026-11-01",
        period_end="2026-11-30",
    )

    store = AnalyticalStore(proc_root)
    store.save_snapshot_data(snapshot_id, pages, sections, edges, behavior, sf_df)
    emb_provider = create_embedding_provider(embedding_backend)
    reranker = create_reranker(reranker_backend)
    retriever = HybridNextStepRetriever(pages, sections, emb_provider, reranker)

    ledger = GovernanceLedger(db_path)
    ledger.register_snapshot(
        snapshot_id=snapshot_id,
        site_domain=JOBS_DOMAIN,
        source_system="jobs_portal_pilot_screaming_frog",
        extraction_version="v2.0",
        embedding_model_id=emb_provider.model_id,
        reranker_model_id=reranker.model_id,
        notes="Cenário Portal de Vagas: topic_hub + facet(noindex) + editorial_collection + step_by_step_journey.",
    )
    docs = [
        DocumentRecord(
            document_id=p.document_id,
            site_domain=JOBS_DOMAIN,
            canonical_url=p.canonical_url or p.url,
            current_url=p.url,
            presentation_role=p.presentation_role,
            first_seen_snapshot=snapshot_id,
            latest_snapshot=snapshot_id,
            latest_content_hash=p.content_hash,
            known_urls=[p.url],
        )
        for p in pages
        if p.document_id
    ]
    ledger.upsert_documents(docs)

    concepts, editorial_assignments = build_jobs_portal_taxonomy(pages)
    suggested_assignments = suggest_concept_assignments(pages, concepts)
    ledger.upsert_taxonomy_concepts(concepts)
    ledger.upsert_concept_assignments(editorial_assignments)
    ledger.upsert_concept_assignments(suggested_assignments)

    engine = DecisionEngine(
        snapshot_id=snapshot_id,
        site_domain=JOBS_DOMAIN,
        pages=pages,
        sections=sections,
        edges=edges,
        behavior=behavior,
        retriever=retriever,
    )
    queue = engine.generate_queue(modes=("seo", "ux"))
    interventions_saved = ledger.upsert_interventions(queue)
    three_maps = engine.audit_three_maps()
    detected_clusters = [
        DetectedCluster(
            cluster_id=c["cluster_id"],
            label=c["cluster_id"].replace("cluster_", "").replace("_", " ").title(),
            member_urls=[u["url"] for u in c["published_urls"]],
            disagreement_notes=c["disagreements"],
        )
        for c in three_maps.get("clusters", [])
    ]
    html_schema_audit = audit_html_snapshots_directory(raw_dir)
    arch_map = build_architecture_map(
        snapshot_id=snapshot_id,
        site_domain=JOBS_DOMAIN,
        pages=pages,
        edges=edges,
        behavior=behavior,
        three_maps=three_maps,
        concepts=concepts,
        editorial_assignments=editorial_assignments,
        suggested_assignments=suggested_assignments,
        detected_clusters=detected_clusters,
        html_schema_audit=html_schema_audit,
    )
    artifact_paths = export_audit_artifacts(
        output_dir=store.snapshot_dir(snapshot_id) / "artifacts",
        arch_map=arch_map,
        interventions=queue,
    )
    deliverable_paths = export_deliverables_bundle(
        output_dir=store.snapshot_dir(snapshot_id) / "deliverables",
        arch_map=arch_map,
        interventions=queue,
    )
    return {
        "snapshot_id": snapshot_id,
        "site_domain": JOBS_DOMAIN,
        "pages": len(pages),
        "interventions_generated": interventions_saved,
        "presentation_roles": arch_map["summary"]["presentation_roles"],
        "audit_artifacts": artifact_paths,
    }


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="archdecision",
        description="ArchDecision — Motor de Decisões e Governança sobre Arquitetura Web",
    )
    parser.add_argument("--root", default=".", help="Diretório raiz do projeto (modo piloto)")
    parser.add_argument("--client", default=None, help="Nome do cliente (usa <clients-base>/<cliente>/<ano-mes>)")
    parser.add_argument("--period", default=None, help="Período ano-mês da auditoria (ex.: 2026-12)")
    parser.add_argument(
        "--clients-base",
        default=None,
        help=r"Pasta base dos clientes (padrão: E:\Clientes\Neil Patel\Clientes)",
    )
    parser.add_argument("--audit-dir", default=None, help="Caminho completo direto da pasta da auditoria")
    sub = parser.add_subparsers(dest="command", required=True)

    p_init = sub.add_parser("init-audit", help="Cria estrutura de pastas do cliente/mês em Neil Patel\\Clientes")
    p_init.add_argument("--domain", default="")

    p_seed = sub.add_parser("seed-pilot", help="Gera e processa o dataset piloto completo em pt-BR")
    p_seed.add_argument("--snapshot", default="pilot_v1")
    p_seed.add_argument("--embedding", default="tfidf_svd")
    p_seed.add_argument("--reranker", default="feature_next_step")

    p_jobs = sub.add_parser("seed-jobs-pilot", help="Gera cenário Portal de Vagas (GOV.UK + SKOS + Facetas)")
    p_jobs.add_argument("--snapshot", default="jobs_v1")
    p_jobs.add_argument("--embedding", default="tfidf_svd")
    p_jobs.add_argument("--reranker", default="feature_next_step")

    p_ing = sub.add_parser("ingest-sf", help="Ingere exports reais do Screaming Frog + GSC/GA4")
    p_ing.add_argument("--snapshot", default=None, help="ID do snapshot (padrão: <periodo> quando --client for usado)")
    p_ing.add_argument("--domain", required=True)
    p_ing.add_argument("--raw-dir", default=None, help="Pasta raw (padrão: <pasta_cliente>/<ano-mes>/raw)")
    p_ing.add_argument("--period-start", default="2026-11-01")
    p_ing.add_argument("--period-end", default="2026-11-30")
    p_ing.add_argument("--embedding", default="tfidf_svd")
    p_ing.add_argument("--reranker", default="feature_next_step")
    p_ing.add_argument(
        "--money-pages",
        default="",
        help="Lista de URLs de valor/dinheiro separadas por vírgula (tratadas com peso >= Home — ADR-0005)",
    )

    p_exp = sub.add_parser("export-llm-pack", help="Exporta evidências em JSONL para Gemini no Antigravity")
    p_exp.add_argument("--output", default="data/processed/llm_pack.jsonl")
    p_exp.add_argument("--status", default="proposed")

    p_imp = sub.add_parser("import-llm-pack", help="Importa anotações JSONL produzidas no Antigravity")
    p_imp.add_argument("--input", required=True)

    p_ver = sub.add_parser("verify-html", help="Verifica intervenção publicada em HTML local ou live")
    p_ver.add_argument("--intervention-id", required=True)
    p_ver.add_argument("--html-file", default=None)
    p_ver.add_argument("--live", action="store_true")

    p_bm = sub.add_parser("benchmark-models", help="Compara múltiplos backends de embedding na amostra rotulada")
    p_bm.add_argument("--snapshot", default="pilot_v2")
    p_bm.add_argument("--backends", default="tfidf_svd")
    p_bm.add_argument("--reranker", default="feature_next_step")
    p_bm.add_argument("--split", default="test")

    p_bq = sub.add_parser("export-bigquery", help="Exporta snapshot e intervenções em NDJSON para BigQuery")
    p_bq.add_argument("--snapshot", default="pilot_v2")
    p_bq.add_argument("--output-dir", default=None)

    p_ux = sub.add_parser("audit-template-live", help="Audita Render JS + Fitts + ARIA em URL pública via Playwright")
    p_ux.add_argument("--url", required=True)

    p_del = sub.add_parser("export-deliverables", help="Gera pacote executivo (Google Docs MD, DOCX, Guia, Jira, PPTX)")
    p_del.add_argument("--snapshot", default="pilot_v2")

    p_man = sub.add_parser("build-html-manifest", help="Gera html_manifest.json a partir de raw/html_snapshots/*.html")
    p_man.add_argument("--raw-dir", default=None, help="Pasta raw (padrão: <cliente>/Arquitetura/<ano-mes>/raw)")

    p_fhtml = sub.add_parser("fetch-htmls", help="Baixa HTMLs do recorte prioritário (anti-SSRF) e gera html_manifest.json")
    p_fhtml.add_argument("--raw-dir", default=None, help="Pasta raw (padrão: <cliente>/Arquitetura/<ano-mes>/raw)")
    p_fhtml.add_argument("--money-pages", default="", help="URLs de valor separadas por vírgula")
    p_fhtml.add_argument("--max-urls", type=int, default=150)

    p_srv = sub.add_parser("serve", help="Inicia servidor Web UI (FastAPI/Starlette)")
    p_srv.add_argument("--host", default="127.0.0.1")
    p_srv.add_argument("--port", type=int, default=8088)

    args = parser.parse_args(argv)
    root = Path(args.root).resolve()
    ws_root, raw_root, proc_root, db_path = resolve_audit_workspace(
        root=root,
        client=args.client,
        period=args.period,
        clients_base=args.clients_base,
        audit_dir=args.audit_dir,
    )

    if args.command == "init-audit":
        if not args.client and not args.audit_dir:
            raise SystemExit("Informe --client \"Nome\" (e opcionalmente --period 2026-12) ou --audit-dir.")
        print(json.dumps(init_audit_workspace(ws_root, domain=args.domain), indent=2, ensure_ascii=False))
    elif args.command == "seed-pilot":
        res = run_seed_pilot(root, args.snapshot, args.embedding, args.reranker)
        print(json.dumps(res, indent=2, ensure_ascii=False))
    elif args.command == "seed-jobs-pilot":
        res = run_jobs_pilot(root, args.snapshot, args.embedding, args.reranker)
        print(json.dumps(res, indent=2, ensure_ascii=False))
    elif args.command == "ingest-sf":
        snap_id = args.snapshot or (args.period or datetime.now().strftime("%Y-%m"))
        raw_dir = Path(args.raw_dir) if args.raw_dir else raw_root
        pages, sections, edges, sf_df = ingest_screaming_frog_export(snap_id, raw_dir)
        behavior = join_gsc_ga4_at_url_period(
            site_domain=args.domain,
            gsc_csv_path=raw_dir / "gsc_pages.csv",
            ga4_csv_path=raw_dir / "ga4_landing_pages.csv",
            period_start=args.period_start,
            period_end=args.period_end,
        )
        store = AnalyticalStore(proc_root)
        store.save_snapshot_data(snap_id, pages, sections, edges, behavior, sf_df)
        emb = create_embedding_provider(args.embedding)
        rr = create_reranker(args.reranker)
        retriever = HybridNextStepRetriever(pages, sections, emb, rr)
        ledger = GovernanceLedger(db_path)
        ledger.register_snapshot(snap_id, args.domain, "screaming_frog", "v2.0", emb.model_id, rr.model_id)
        docs = [
            DocumentRecord(
                document_id=p.document_id,
                site_domain=args.domain,
                canonical_url=p.canonical_url or p.url,
                current_url=p.url,
                presentation_role=p.presentation_role,
                first_seen_snapshot=snap_id,
                latest_snapshot=snap_id,
                latest_content_hash=p.content_hash,
                known_urls=[p.url],
            )
            for p in pages
            if p.http_status == 200 and p.document_id
        ]
        if docs:
            ledger.upsert_documents(docs)

        money_pages = [u.strip() for u in (args.money_pages or "").split(",") if u.strip()]
        engine = DecisionEngine(
            snap_id,
            args.domain,
            pages,
            sections,
            edges,
            behavior,
            retriever,
            store.load_sf_baseline(snap_id),
            money_page_urls=money_pages,
        )
        queue = engine.generate_queue()
        saved = ledger.upsert_interventions(queue)
        three_maps = engine.audit_three_maps()
        (store.snapshot_dir(snap_id) / "three_maps_audit.json").write_text(
            json.dumps(three_maps, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        detected_clusters = [
            DetectedCluster(
                cluster_id=c["cluster_id"],
                label=c["cluster_id"].replace("cluster_", "").replace("_", " ").title(),
                member_urls=[u["url"] for u in c["published_urls"]],
                disagreement_notes=c["disagreements"],
            )
            for c in three_maps.get("clusters", [])
        ]
        transitions = ingest_navigation_transitions(raw_dir / "navigation_transitions.csv", args.domain)
        arch_map = build_architecture_map(
            snapshot_id=snap_id,
            site_domain=args.domain,
            pages=pages,
            edges=edges,
            behavior=behavior,
            three_maps=three_maps,
            concepts=[],
            editorial_assignments=[],
            suggested_assignments=[],
            detected_clusters=detected_clusters,
            html_schema_audit=audit_html_snapshots_directory(raw_dir),
            navigation_flow_audit=cross_check_offered_vs_observed_paths(pages, edges, transitions, args.domain),
            template_ux_audit=audit_template_samples_from_dir(raw_dir),
            crux_audit=load_crux_csv(raw_dir / "crux_metrics.csv"),
            money_page_urls=money_pages,
        )
        artifacts = export_audit_artifacts(store.snapshot_dir(snap_id) / "artifacts", arch_map, queue)
        deliverables = export_deliverables_bundle(store.snapshot_dir(snap_id) / "deliverables", arch_map, queue)
        print(
            json.dumps(
                {
                    "workspace_dir": str(ws_root),
                    "snapshot_id": snap_id,
                    "pages": len(pages),
                    "sections": len(sections),
                    "interventions": saved,
                    "audit_artifacts": artifacts,
                    "deliverables": deliverables,
                },
                indent=2,
                ensure_ascii=False,
            )
        )
    elif args.command == "export-llm-pack":
        ledger = GovernanceLedger(db_path)
        print(json.dumps(export_evidence_pack(ledger, root / args.output, status=args.status), indent=2, ensure_ascii=False))
    elif args.command == "import-llm-pack":
        ledger = GovernanceLedger(db_path)
        print(json.dumps(import_llm_annotations(ledger, Path(args.input)), indent=2, ensure_ascii=False))
    elif args.command == "verify-html":
        ledger = GovernanceLedger(db_path)
        item = ledger.get_intervention(args.intervention_id)
        if not item:
            raise SystemExit(f"Intervenção não encontrada: {args.intervention_id}")
        out = verify_intervention_in_html(item, html_file_path=args.html_file, fetch_live=args.live)
        vid = ledger.record_verification(
            intervention_id=args.intervention_id,
            source_http_status=out["source_http_status"],
            link_found_in_page=out["link_found_in_page"],
            link_found_in_section=out["link_found_in_section"],
            anchor_matched=out["anchor_matched"],
            found_anchor=out["found_anchor"],
            target_http_status=out["target_http_status"],
            passed=out["passed"],
            details=out["details"],
        )
        print(json.dumps({"verification_id": vid, **out}, indent=2, ensure_ascii=False))
    elif args.command == "benchmark-models":
        store = AnalyticalStore(proc_root)
        ledger = GovernanceLedger(db_path)
        pages = store.load_pages(args.snapshot)
        sections = store.load_sections(args.snapshot)
        sf_baseline = store.load_sf_baseline(args.snapshot)
        labels = ledger.list_labels(split="all", limit=1000)
        backends = [b.strip() for b in args.backends.split(",") if b.strip()]
        res = compare_embedding_models(
            pages=pages,
            sections=sections,
            labels=labels,
            sf_baseline=sf_baseline,
            backends=backends,
            reranker_backend=args.reranker,
            split=args.split,
        )
        print(json.dumps(res, indent=2, ensure_ascii=False))
    elif args.command == "export-bigquery":
        store = AnalyticalStore(proc_root)
        ledger = GovernanceLedger(db_path)
        pages = store.load_pages(args.snapshot)
        edges = store.load_edges(args.snapshot)
        behavior = store.load_behavior(args.snapshot)
        from archdecision.schemas import InterventionRecord

        raw_ints = ledger.list_interventions(snapshot_id=args.snapshot, limit=500)
        ints = [InterventionRecord(**r) for r in raw_ints]
        out_dir = Path(args.output_dir) if args.output_dir else (store.snapshot_dir(args.snapshot) / "bigquery_ndjson")
        files = export_bigquery_ndjson(out_dir, args.snapshot, pages, edges, behavior, ints)
        print(json.dumps({"snapshot_id": args.snapshot, "files": files}, indent=2, ensure_ascii=False))
    elif args.command == "audit-template-live":
        res = sample_url_with_playwright(args.url)
        print(json.dumps(res, indent=2, ensure_ascii=False))
    elif args.command == "export-deliverables":
        store = AnalyticalStore(proc_root)
        ledger = GovernanceLedger(db_path)
        arch_path = store.snapshot_dir(args.snapshot) / "artifacts" / "architecture_map.json"
        if not arch_path.exists():
            raise SystemExit(f"architecture_map.json não encontrado para '{args.snapshot}'.")
        arch_map = json.loads(arch_path.read_text(encoding="utf-8"))
        from archdecision.schemas import InterventionRecord

        ints = [InterventionRecord(**r) for r in ledger.list_interventions(snapshot_id=args.snapshot, limit=500)]
        out = export_deliverables_bundle(store.snapshot_dir(args.snapshot) / "deliverables", arch_map, ints)
        print(json.dumps(out, indent=2, ensure_ascii=False))
    elif args.command == "build-html-manifest":
        rdir = Path(args.raw_dir) if args.raw_dir else raw_root
        print(json.dumps(build_html_manifest_from_dir(rdir), indent=2, ensure_ascii=False))
    elif args.command == "fetch-htmls":
        rdir = Path(args.raw_dir) if args.raw_dir else raw_root
        extra = [u.strip() for u in (args.money_pages or "").split(",") if u.strip()]
        urls = collect_priority_urls(rdir, extra_urls=extra, max_urls=args.max_urls)
        print(json.dumps(fetch_html_snapshots(rdir, urls=urls, max_urls=args.max_urls), indent=2, ensure_ascii=False))
    elif args.command == "serve":
        import uvicorn
        from archdecision.web.api import create_app

        app = create_app(ws_root)
        uvicorn.run(app, host=args.host, port=args.port)


if __name__ == "__main__":
    main()
