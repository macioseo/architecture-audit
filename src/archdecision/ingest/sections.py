"""Extração de seções editoriais preservando posição, heading_path e identidade estável.

Separa conteúdo editorial de menu/footer/módulos repetidos para embeddings,
enquanto preserva os links de todas as zonas do DOM para o grafo estrutural.
Autor: José SEO Ayres (maciotaseo@gmail.com | https://maciota.com.br)
"""

from __future__ import annotations

import hashlib
import re
import unicodedata
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup, Tag

from archdecision.schemas import LinkEdgeRecord, SectionRecord

STRUCTURAL_TAGS = {"nav", "header", "footer", "aside"}
BOILERPLATE_CLASS_PATTERNS = re.compile(
    r"(nav|menu|footer|header|sidebar|aside|breadcrumb|cookie|related|share|widget-area|sidebar-widget)",
    re.IGNORECASE,
)


def normalize_text(text: str) -> str:
    text = re.sub(r"\s+", " ", text or "").strip()
    return text


def slugify_pt(text: str) -> str:
    nfkd = unicodedata.normalize("NFKD", text.lower())
    ascii_only = "".join(c for c in nfkd if not unicodedata.combining(c))
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_only).strip("-")
    return slug or "introducao"


def compute_text_hash(text: str) -> str:
    cleaned = normalize_text(text).lower()
    return hashlib.sha256(cleaned.encode("utf-8")).hexdigest()[:16]


def compute_simhash_hex(text: str) -> str:
    """SimHash de 64 bits tolerante a pequenas edições editoriais na seção."""
    tokens = re.findall(r"[a-z0-9à-ÿ]{3,}", text.lower())
    if not tokens:
        return "0000000000000000"
    bits = [0] * 64
    for tok in tokens:
        h = int(hashlib.md5(tok.encode("utf-8")).hexdigest()[:16], 16)
        for i in range(64):
            bits[i] += 1 if (h >> i) & 1 else -1
    fingerprint = 0
    for i, val in enumerate(bits):
        if val >= 0:
            fingerprint |= 1 << i
    return f"{fingerprint:016x}"


def compute_section_uid(url: str, heading_path: str, text_content: str) -> str:
    url_norm = url.rstrip("/").lower()
    h_slug = slugify_pt(heading_path)[:48]
    raw = f"{url_norm}::{h_slug}"
    prefix = hashlib.sha1(raw.encode("utf-8")).hexdigest()[:10]
    sh = compute_simhash_hex(text_content)[:6]
    return f"sec_{prefix}_{sh}"


def infer_implicit_question(heading_path: str, text: str) -> str:
    """Deriva uma pergunta implícita determinística baseada no heading e pistas do texto."""
    t_lower = text.lower()
    heading_leaf = heading_path.split(" > ")[-1].strip() if heading_path else ""
    if heading_leaf.endswith("?"):
        return heading_leaf
    if any(w in t_lower for w in ("preço", "custo", "quanto custa", "investimento", "orçamento")):
        return f"Quanto custa e como avaliar {heading_leaf or 'esta solução'}?"
    if any(w in t_lower for w in ("redirect", "301", "migração", "queda de tráfego", "erro 404")):
        return f"Como validar e evitar perdas em {heading_leaf or 'migração'}?"
    if any(w in t_lower for w in ("comparar", "diferença", "versus", " vs ", "alternativa")):
        return f"Como comparar alternativas em {heading_leaf or 'neste cenário'}?"
    if any(w in t_lower for w in ("risco", "garantia", "prova", "resultado", "case", "metodologia")):
        return f"Qual evidência prática comprova {heading_leaf or 'este resultado'}?"
    if any(w in t_lower for w in ("suporte", "erro", "bug", "compatibilidade", "manutenção", "lentidão")):
        return f"Como diagnosticar e corrigir problemas de {heading_leaf or 'implantação'}?"
    if heading_leaf:
        return f"Qual é o próximo passo prático após entender {heading_leaf}?"
    return "Qual recurso complementa e aprofunda este trecho?"


def _classify_dom_zone(tag: Tag) -> str:
    for parent in [tag, *tag.parents]:
        if not isinstance(parent, Tag):
            continue
        name = (parent.name or "").lower()
        if name == "nav":
            return "Navigation"
        if name == "header":
            return "Header"
        if name == "footer":
            return "Footer"
        if name == "aside":
            return "Aside"
        cls = " ".join(parent.get("class") or [])
        elem_id = str(parent.get("id") or "")
        hint = f"{cls} {elem_id}"
        if BOILERPLATE_CLASS_PATTERNS.search(hint):
            if "footer" in hint.lower():
                return "Footer"
            if "nav" in hint.lower() or "menu" in hint.lower():
                return "Navigation"
            if "breadcrumb" in hint.lower():
                return "Breadcrumb"
            return "Aside"
    return "Content"


def extract_sections_from_html(
    snapshot_id: str,
    url: str,
    html: str,
    include_edges: bool = True,
) -> tuple[str, str, list[SectionRecord], list[LinkEdgeRecord]]:
    """Extrai title, h1, seções editoriais limpas e todas as arestas de link rotuladas por zona DOM."""
    soup = BeautifulSoup(html, "lxml")

    title = normalize_text(soup.title.get_text(" ")) if soup.title else ""
    h1_tag = soup.find("h1")
    h1 = normalize_text(h1_tag.get_text(" ")) if h1_tag else ""

    edges: list[LinkEdgeRecord] = []
    if include_edges:
        parsed_src = urlparse(url)
        for a in soup.find_all("a", href=True):
            href = str(a.get("href") or "").strip()
            if not href or href.startswith(("#", "mailto:", "tel:", "javascript:")):
                continue
            abs_target = urljoin(url, href).split("#")[0]
            parsed_tgt = urlparse(abs_target)
            if parsed_tgt.netloc and parsed_tgt.netloc != parsed_src.netloc:
                continue
            dom_zone = _classify_dom_zone(a)
            rel_vals = [r.lower() for r in (a.get("rel") or [])]
            edges.append(
                LinkEdgeRecord(
                    snapshot_id=snapshot_id,
                    source_url=url,
                    target_url=abs_target,
                    anchor_text=normalize_text(a.get_text(" ")),
                    dom_zone=dom_zone,
                    link_type="hyperlink",
                    is_follow="nofollow" not in rel_vals,
                )
            )

    # Isola área principal editorial para embeddings (removendo boilerplate)
    main_container = soup.find("main") or soup.find("article") or soup.body or soup
    clean_soup = BeautifulSoup(str(main_container), "lxml")
    for tag in clean_soup.find_all(["script", "style", "noscript", "nav", "header", "footer", "aside"]):
        tag.decompose()
    for tag in list(clean_soup.find_all(True)):
        if tag.attrs is None:
            continue
        cls = " ".join(tag.get("class") or [])
        elem_id = str(tag.get("id") or "")
        if BOILERPLATE_CLASS_PATTERNS.search(f"{cls} {elem_id}") and tag.name not in {"main", "article", "body"}:
            tag.decompose()

    sections: list[SectionRecord] = []
    heading_stack: dict[int, str] = {}
    if h1:
        heading_stack[1] = h1

    section_idx = 0
    for elem in clean_soup.find_all(["h1", "h2", "h3", "h4", "p", "li"]):
        tag_name = elem.name.lower()
        text = normalize_text(elem.get_text(" "))
        if not text:
            continue

        if tag_name in {"h1", "h2", "h3", "h4"}:
            level = int(tag_name[1])
            heading_stack[level] = text
            for deeper in list(heading_stack.keys()):
                if deeper > level:
                    del heading_stack[deeper]
            continue

        # Ignora micro-trechos de UI sem substância editorial
        if len(text) < 45:
            continue

        heading_path = " > ".join(heading_stack[k] for k in sorted(heading_stack.keys())) or title or url
        links_in_block: list[dict[str, str]] = []
        for a in elem.find_all("a", href=True):
            href = str(a.get("href") or "").strip()
            if href and not href.startswith(("#", "mailto:", "tel:", "javascript:")):
                links_in_block.append(
                    {
                        "target_url": urljoin(url, href).split("#")[0],
                        "anchor": normalize_text(a.get_text(" ")),
                    }
                )

        sec_uid = compute_section_uid(url, heading_path, text)
        sections.append(
            SectionRecord(
                snapshot_id=snapshot_id,
                section_uid=sec_uid,
                url=url,
                dom_zone="Content",
                heading_path=heading_path,
                section_index=section_idx,
                text_content=text,
                text_hash=compute_text_hash(text),
                implicit_question=infer_implicit_question(heading_path, text),
                existing_links=links_in_block,
            )
        )
        section_idx += 1

    return title, h1, sections, edges
