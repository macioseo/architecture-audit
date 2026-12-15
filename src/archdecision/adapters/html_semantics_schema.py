"""Auditor determinístico de HTML Semântico (landmarks, headings) e Schema.org (JSON-LD).

Opera sobre `html_snapshots` locais (sem depender de navegador ou LLM) para detectar:
- Ausência de landmarks semânticos (<main>, <nav>, <header>, <footer>) e atributo <html lang>.
- Ausência ou duplicidade de <h1> e saltos na hierarquia de headings (ex.: h1 -> h4).
- Links não rastreáveis / dependentes de JS (<a href="#">, javascript:..., elementos com onclick).
- Blocos JSON-LD (Schema.org): @types declarados, erros de sintaxe JSON, presença de author/dateModified
  e verificação básica se o autor declarado em Schema aparece no texto visível da página.

Autor: José SEO Ayres (maciotaseo@gmail.com | https://maciota.com.br)
"""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from bs4 import BeautifulSoup

from archdecision.ingest.html_snapshots import safe_read_html_text

from archdecision.retrieval.lexical import fold_pt, tokenize_pt

GENERIC_HEADINGS = {
    "introducao", "conclusao", "saiba mais", "veja tambem", "resumo",
    "leia mais", "sobre", "detalhes", "informacoes", "outros",
}
GENERIC_ALT_VALUES = {
    "imagem", "image", "foto", "photo", "banner", "img", "figura",
    "ilustracao", "sem titulo", "untitled", "thumbnail", "thumb",
}
OPAQUE_FILENAME_RE = re.compile(
    r"^(img[_-]?\d+|dsc[_-]?\d+|whatsapp[-_ ]?image.*|screenshot.*|captura.*|image\d+|foto\d+|[0-9a-f]{12,}|[0-9_-]{5,})$",
    re.IGNORECASE,
)


def _extract_jsonld_items(soup: BeautifulSoup) -> tuple[list[dict[str, Any]], list[str]]:
    items: list[dict[str, Any]] = []
    errors: list[str] = []
    for script in soup.find_all("script", attrs={"type": "application/ld+json"}):
        raw = (script.string or script.get_text() or "").strip()
        if not raw:
            continue
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError as exc:
            errors.append(f"JSON-LD inválido: {exc.msg} (linha {exc.lineno})")
            continue
        if isinstance(parsed, list):
            items.extend(x for x in parsed if isinstance(x, dict))
        elif isinstance(parsed, dict):
            if "@graph" in parsed and isinstance(parsed["@graph"], list):
                items.extend(x for x in parsed["@graph"] if isinstance(x, dict))
            else:
                items.append(parsed)
    return items, errors


def _collect_schema_types(items: list[dict[str, Any]]) -> list[str]:
    types: list[str] = []
    for it in items:
        t = it.get("@type")
        if isinstance(t, str):
            types.append(t)
        elif isinstance(t, list):
            types.extend(str(x) for x in t)
    return list(dict.fromkeys(types))


def _extract_schema_authors(items: list[dict[str, Any]]) -> list[str]:
    authors: list[str] = []
    for it in items:
        auth = it.get("author")
        if isinstance(auth, dict) and auth.get("name"):
            authors.append(str(auth["name"]))
        elif isinstance(auth, list):
            for a in auth:
                if isinstance(a, dict) and a.get("name"):
                    authors.append(str(a["name"]))
                elif isinstance(a, str):
                    authors.append(a)
        elif isinstance(auth, str):
            authors.append(auth)
        if it.get("@type") == "Person" and it.get("name"):
            authors.append(str(it["name"]))
    return list(dict.fromkeys(authors))


def _classify_page_model(url: str, schema_types: list[str]) -> str:
    path = (urlparse(url).path or "/").lower().strip("/")
    segs = [s for s in path.split("/") if s]
    if not segs or (len(segs) == 1 and segs[0] in {"en", "es", "pt", "pt-br"}):
        return "home"
    low_types = {t.lower() for t in schema_types}
    if any(k in f"/{path}/" for k in ("/categoria/", "/category/", "/product-category/", "/categoria-produto/", "/categoria-servico/")):
        return "categoria"
    if "product" in low_types or any(k in f"/{path}/" for k in ("/produto/", "/product/")):
        return "produto"
    if "service" in low_types or any(k in f"/{path}/" for k in ("/servico/", "/servicos/", "/service/", "/services/")):
        return "servico"
    if "collectionpage" in low_types and len(segs) <= 2:
        return "categoria"
    return "blogpost"


def _audit_breadcrumbs_for_page(soup: BeautifulSoup, jsonld_items: list[dict[str, Any]]) -> dict[str, Any]:
    visual_items: list[str] = []
    bc_containers = soup.find_all(
        lambda t: t.name in {"nav", "div", "ol", "ul", "p", "section"}
        and (
            "breadcrumb" in " ".join(t.get("class") or []).lower()
            or "breadcrumb" in str(t.get("id") or "").lower()
            or "breadcrumb" in str(t.get("aria-label") or "").lower()
            or "breadcrumblist" in str(t.get("itemtype") or "").lower()
        )
    )
    if bc_containers:
        first_bc = bc_containers[0]
        links_or_spans = first_bc.find_all(["a", "span", "li"])
        seen_txt: set[str] = set()
        for el in links_or_spans:
            txt = " ".join(el.get_text(" ", strip=True).split())
            if txt and len(txt) <= 80 and txt not in seen_txt and txt not in {">", "/", "»", "›"}:
                seen_txt.add(txt)
                visual_items.append(txt)
        if not visual_items:
            raw_txt = " ".join(first_bc.get_text(" ", strip=True).split())
            if raw_txt:
                visual_items = [p.strip() for p in re.split(r"[>/»›]", raw_txt) if p.strip()][:8]

    schema_items: list[str] = []
    for it in jsonld_items:
        t = it.get("@type")
        types = [t] if isinstance(t, str) else (list(t) if isinstance(t, list) else [])
        if any(str(x).lower() == "breadcrumblist" for x in types):
            elems = it.get("itemListElement") or []
            if isinstance(elems, list):
                for el in elems:
                    if isinstance(el, dict):
                        name = el.get("name") or (el.get("item") or {}).get("name") if isinstance(el.get("item"), dict) else el.get("name")
                        if name:
                            schema_items.append(str(name).strip())

    has_visual = len(visual_items) >= 2 or bool(bc_containers)
    has_schema = len(schema_items) >= 1
    aligned = has_visual and has_schema
    return {
        "has_visual": has_visual,
        "visual_items": visual_items[:8],
        "has_schema": has_schema,
        "schema_items": schema_items[:8],
        "aligned": aligned,
    }


def _format_heading_item(item: Any) -> str:
    if isinstance(item, dict):
        return f"{str(item.get('level', 'h2')).upper()}: {str(item.get('text', '')).strip()}"
    return str(item).strip()


def _build_recommended_headings(url: str, page_model: str, heading_outline: list[Any]) -> list[str]:
    parsed_items: list[tuple[int, str]] = []
    for item in heading_outline:
        if isinstance(item, dict):
            lvl_raw = str(item.get("level", "")).lower().lstrip("h")
            txt = str(item.get("text", "")).strip()
            if lvl_raw.isdigit() and txt:
                parsed_items.append((int(lvl_raw), txt))
        else:
            m = re.match(r"^H([1-6]):\s*(.+)$", str(item).strip(), re.IGNORECASE)
            if m:
                parsed_items.append((int(m.group(1)), m.group(2).strip()))

    h1_text = next((txt for lvl, txt in parsed_items if lvl == 1), "")
    if not h1_text:
        slug_leaf = (urlparse(url).path or "/").strip("/").split("/")[-1].replace("-", " ").strip()
        h1_text = slug_leaf.title() if slug_leaf else f"Página Principal ({page_model})"

    rec: list[str] = [f"H1: {h1_text}"]
    prev_lvl = 1
    for lvl, txt in parsed_items:
        if lvl == 1 and txt == h1_text:
            continue
        norm = fold_pt(txt)
        clean_txt = f"{txt} — {h1_text}" if norm in GENERIC_HEADINGS else txt
        target_lvl = 2 if lvl == 1 else min(lvl, prev_lvl + 1, 3)
        rec.append(f"H{target_lvl}: {clean_txt}")
        prev_lvl = target_lvl
        if len(rec) >= 10:
            break
    if len(rec) == 1:
        rec.append(f"H2: Visão Geral e Escopo — {h1_text}")
        rec.append("H3: Requisitos Técnicos e Próximos Passos")
    return rec


def audit_single_html_document(url: str, html: str) -> dict[str, Any]:
    soup = BeautifulSoup(html, "lxml")

    html_tag = soup.find("html")
    lang_attr = str(html_tag.get("lang") or "").strip() if html_tag else ""

    landmarks = {
        "main": soup.find("main") is not None,
        "nav": soup.find("nav") is not None,
        "header": soup.find("header") is not None,
        "footer": soup.find("footer") is not None,
    }
    missing_landmarks = [k for k, present in landmarks.items() if not present]

    # Hierarquia de headings (h1..h6) + coerência semântica H1 -> H2 -> H3 (ADR-0005)
    headings = [(int(tag.name[1]), tag.get_text(" ", strip=True)) for tag in soup.find_all(["h1", "h2", "h3", "h4", "h5", "h6"])]
    h1_texts = [txt for lvl, txt in headings if lvl == 1]
    h1_count = len(h1_texts)
    h1_tokens = set(tokenize_pt(h1_texts[0])) if h1_texts else set()

    heading_skips: list[str] = []
    generic_or_weak_headings: list[str] = []
    heading_outline: list[dict[str, Any]] = []
    prev_lvl = 0
    current_h2 = ""
    for lvl, txt in headings:
        if prev_lvl > 0 and lvl > prev_lvl + 1:
            heading_skips.append(f"h{prev_lvl} -> h{lvl} ('{txt[:40]}')")
        if lvl == 2:
            current_h2 = txt
        folded_h = fold_pt(txt)
        if lvl in {2, 3} and folded_h in GENERIC_HEADINGS:
            generic_or_weak_headings.append(f"h{lvl}: '{txt}' (genérico — não especifica o tema do pai)")
        heading_outline.append(
            {
                "level": f"h{lvl}",
                "text": txt[:90],
                "parent": h1_texts[0][:60] if lvl == 2 and h1_texts else (current_h2[:60] if lvl == 3 else ""),
            }
        )
        prev_lvl = lvl

    # Auditoria de Imagens Editoriais: ALT text + Nome do Arquivo (ADR-0005)
    editorial_scope = soup.find("main") or soup.find("article") or soup.body or soup
    img_tags = editorial_scope.find_all("img") if editorial_scope else []
    images_total = len(img_tags)
    images_missing_alt = 0
    images_generic_alt = 0
    images_opaque_filename = 0
    images_contextual_ok = 0
    image_findings: list[dict[str, Any]] = []

    for img in img_tags:
        role = str(img.get("role") or "").lower()
        alt_raw = img.get("alt")
        if role in {"presentation", "none"} and alt_raw == "":
            continue
        src = str(img.get("src") or img.get("data-src") or "").strip()
        filename = Path(urlparse(src).path).stem if src else ""
        alt_clean = str(alt_raw).strip() if alt_raw is not None else ""
        alt_folded = fold_pt(alt_clean)

        img_issues: list[str] = []
        if not alt_clean:
            images_missing_alt += 1
            img_issues.append("ALT text ausente ou vazio em imagem editorial.")
        elif alt_folded in GENERIC_ALT_VALUES or len(alt_clean) < 5:
            images_generic_alt += 1
            img_issues.append(f"ALT text genérico ('{alt_clean}').")

        if not filename or OPAQUE_FILENAME_RE.match(filename):
            images_opaque_filename += 1
            img_issues.append(f"Nome de arquivo opaco/não descritivo ('{filename or src}').")

        # Verifica conexão de contexto entre (ALT + filename) e o tema do H1
        img_tokens = set(tokenize_pt(f"{alt_clean} {filename.replace('-', ' ').replace('_', ' ')}"))
        context_overlap = sorted(img_tokens & h1_tokens) if h1_tokens else []
        if not img_issues:
            images_contextual_ok += 1

        if img_issues:
            image_findings.append(
                {
                    "src": src,
                    "filename": filename,
                    "alt": alt_clean,
                    "h1_context_terms_matched": context_overlap,
                    "issues": img_issues,
                }
            )

    # Links falsos / dependentes de JS
    uncrawlable_links: list[dict[str, str]] = []
    for a in soup.find_all("a"):
        href = str(a.get("href") or "").strip()
        if not href or href == "#" or href.lower().startswith("javascript:"):
            uncrawlable_links.append(
                {"tag": "a", "href": href or "(ausente)", "text": a.get_text(" ", strip=True)[:50]}
            )
    for elem in soup.find_all(attrs={"onclick": True}):
        if elem.name not in {"button", "input"}:
            uncrawlable_links.append(
                {"tag": elem.name, "href": "onclick", "text": elem.get_text(" ", strip=True)[:50]}
            )

    # Schema.org (JSON-LD)
    jsonld_items, jsonld_errors = _extract_jsonld_items(soup)
    schema_types = _collect_schema_types(jsonld_items)
    schema_authors = _extract_schema_authors(jsonld_items)
    has_date_modified = any("dateModified" in it or "datePublished" in it for it in jsonld_items)
    page_model = _classify_page_model(url, schema_types)
    breadcrumbs_audit = _audit_breadcrumbs_for_page(soup, jsonld_items)

    visible_folded = fold_pt(soup.get_text(" ", strip=True))
    author_visible_match = all(fold_pt(a) in visible_folded for a in schema_authors) if schema_authors else None

    issues: list[str] = []
    if not lang_attr:
        issues.append("Atributo <html lang> ausente.")
    if missing_landmarks:
        issues.append(f"Landmarks semânticos ausentes: {', '.join(missing_landmarks)}.")
    if h1_count != 1:
        issues.append(f"Contagem de <h1> fora do padrão ({h1_count} encontrados).")
    if heading_skips:
        issues.append(f"Salto na hierarquia de headings: {heading_skips[0]}.")
    if generic_or_weak_headings:
        issues.append(f"{len(generic_or_weak_headings)} heading(s) genérico(s) que não especificam o pai H1/H2.")
    if images_missing_alt or images_generic_alt or images_opaque_filename:
        issues.append(
            f"Contexto de imagens incompleto: {images_missing_alt} sem ALT, {images_generic_alt} ALT genérico, {images_opaque_filename} filename opaco."
        )
    if uncrawlable_links:
        issues.append(f"{len(uncrawlable_links)} link(s) não rastreável(is) (#, javascript: ou onclick).")
    if jsonld_errors:
        issues.extend(jsonld_errors)
    if not jsonld_items:
        issues.append("Nenhum bloco Schema.org (JSON-LD) encontrado.")
    elif author_visible_match is False:
        issues.append("Autor declarado no JSON-LD não aparece no texto visível da página.")

    return {
        "url": url,
        "page_model": page_model,
        "lang": lang_attr,
        "missing_landmarks": missing_landmarks,
        "h1_count": h1_count,
        "heading_skips": heading_skips,
        "generic_or_weak_headings": generic_or_weak_headings,
        "heading_outline": heading_outline[:20],
        "recommended_headings": _build_recommended_headings(url, page_model, heading_outline[:20]),
        "breadcrumbs": breadcrumbs_audit,
        "images_audit": {
            "total_editorial_images": images_total,
            "contextual_ok": images_contextual_ok,
            "missing_alt": images_missing_alt,
            "generic_alt": images_generic_alt,
            "opaque_filename": images_opaque_filename,
            "findings": image_findings[:10],
        },
        "uncrawlable_links_count": len(uncrawlable_links),
        "uncrawlable_links": uncrawlable_links[:10],
        "schema_types": schema_types,
        "schema_authors": schema_authors,
        "has_date_signal": has_date_modified,
        "author_visible_match": author_visible_match,
        "jsonld_errors": jsonld_errors,
        "issues": issues,
    }


def audit_html_snapshots_directory(raw_dir: str | Path) -> dict[str, Any]:
    """Audita todos os HTMLs declarados em `html_manifest.json` dentro de `raw_dir`."""
    rdir = Path(raw_dir)
    manifest_path = rdir / "html_manifest.json"
    if not manifest_path.exists():
        return {"available": False, "pages_audited": 0, "pages": []}

    manifest: dict[str, str] = json.loads(manifest_path.read_text(encoding="utf-8"))
    page_reports: list[dict[str, Any]] = []
    schema_type_counts: Counter[str] = Counter()
    issue_counts: Counter[str] = Counter()

    for url, rel_path in manifest.items():
        html_file = rdir / rel_path
        try:
            html_text = safe_read_html_text(html_file)
        except OSError:
            continue
        rep = audit_single_html_document(url, html_text)
        page_reports.append(rep)
        for t in rep["schema_types"]:
            schema_type_counts[t] += 1
        for iss in rep["issues"]:
            issue_counts[iss.split(":")[0]] += 1

    models_order = ("home", "categoria", "produto", "servico", "blogpost")
    breadcrumbs_by_model: dict[str, dict[str, Any]] = {}
    heading_fix_examples_by_model: dict[str, dict[str, Any]] = {}

    for model_name in models_order:
        subset = [r for r in page_reports if r.get("page_model") == model_name]
        if not subset:
            breadcrumbs_by_model[model_name] = {
                "pages_count": 0,
                "visual_present": 0,
                "schema_present": 0,
                "aligned_count": 0,
                "status": "not_found_in_crawl",
            }
            continue
        vis_cnt = sum(1 for r in subset if r["breadcrumbs"]["has_visual"])
        sch_cnt = sum(1 for r in subset if r["breadcrumbs"]["has_schema"])
        aln_cnt = sum(1 for r in subset if r["breadcrumbs"]["aligned"])
        breadcrumbs_by_model[model_name] = {
            "pages_count": len(subset),
            "visual_present": vis_cnt,
            "schema_present": sch_cnt,
            "aligned_count": aln_cnt,
            "status": "aligned" if aln_cnt == len(subset) else "visual_or_schema_gap",
            "sample_visual": next((r["breadcrumbs"]["visual_items"] for r in subset if r["breadcrumbs"]["visual_items"]), []),
            "sample_schema": next((r["breadcrumbs"]["schema_items"] for r in subset if r["breadcrumbs"]["schema_items"]), []),
        }
        # Escolhe 1 página real com falha de headings (ou a 1ª do modelo) para exemplo Antes/Depois
        candidate = next(
            (r for r in subset if r["heading_skips"] or r["generic_or_weak_headings"] or r["h1_count"] != 1),
            subset[0],
        )
        heading_fix_examples_by_model[model_name] = {
            "url": candidate["url"],
            "issues": candidate["heading_skips"] + candidate["generic_or_weak_headings"],
            "current_headings": [_format_heading_item(h) for h in candidate["heading_outline"][:10]],
            "recommended_headings": candidate["recommended_headings"][:10],
        }

    return {
        "available": True,
        "pages_audited": len(page_reports),
        "pages_without_schema": sum(1 for r in page_reports if not r["schema_types"]),
        "pages_with_heading_skips": sum(1 for r in page_reports if r["heading_skips"]),
        "pages_with_weak_headings": sum(1 for r in page_reports if r["generic_or_weak_headings"]),
        "pages_with_image_context_issues": sum(
            1
            for r in page_reports
            if (
                r["images_audit"]["missing_alt"]
                + r["images_audit"]["generic_alt"]
                + r["images_audit"]["opaque_filename"]
            )
            > 0
        ),
        "pages_with_uncrawlable_links": sum(1 for r in page_reports if r["uncrawlable_links_count"] > 0),
        "breadcrumbs_by_model": breadcrumbs_by_model,
        "heading_fix_examples_by_model": heading_fix_examples_by_model,
        "schema_types_distribution": dict(schema_type_counts),
        "top_issues": dict(issue_counts.most_common(10)),
        "pages": page_reports,
    }
