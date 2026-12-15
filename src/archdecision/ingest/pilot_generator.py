"""Gerador do site-piloto realista em pt-BR no formato exato de exports do Screaming Frog + GSC + GA4.

Inclui:
- Dois grupos contrastantes: guias técnicos + páginas comerciais/cases/checklists/suporte.
- Casos reais de teste: destino 301, destino 404, canonical conflitante, formulário noindex (UX ok / SEO bloqueado),
  glossários (vizinhos temáticos inúteis), links errados existentes em produção e parágrafos autossuficientes ('nenhum_link').
- Amostra rotulada pt-BR com 160+ pares (trecho -> destino) separada por cluster (train vs test).

Autor: José SEO Ayres (maciotaseo@gmail.com | https://maciota.com.br)
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import pandas as pd

from archdecision.domain.models import ConceptAssignment, TaxonomyConcept
from archdecision.ingest.sections import compute_section_uid, extract_sections_from_html
from archdecision.schemas import EvaluationLabelRecord, PageRecord

BASE_DOMAIN = "consultoriaseo-piloto.com.br"
BASE_URL = f"https://{BASE_DOMAIN}"


def _build_html(
    title: str,
    h1: str,
    sections: list[tuple[str, str]],
    nav_links: list[tuple[str, str]],
    author_name: str = "",
    status: int = 200,
) -> str:
    nav_html = "".join(f'<a href="{u}">{lbl}</a>' for u, lbl in nav_links)
    body_blocks = []
    for heading, para_html in sections:
        body_blocks.append(f"<section><h2>{heading}</h2><p>{para_html}</p></section>")
    author_block = f'<p class="byline">Autor: {author_name}</p>' if author_name else ""
    img_block = ""
    if status == 200:
        if "glossario" in title.lower():
            # Exemplo proposital de imagem com filename opaco e ALT genérico para auditoria pegar
            img_block = '<img src="/assets/IMG_2026001.jpg" alt="imagem">'
        else:
            slug_img = title.lower().split(":")[0].replace(" ", "-")[:40]
            img_block = f'<img src="/assets/{slug_img}.webp" alt="{h1}">'
    jsonld_tag = ""
    if status == 200 and author_name:
        payload = {
            "@context": "https://schema.org",
            "@type": "Article",
            "headline": h1,
            "author": {"@type": "Person", "name": author_name},
            "dateModified": "2026-11-20",
        }
        jsonld_tag = f'<script type="application/ld+json">{json.dumps(payload, ensure_ascii=False)}</script>'
    footer_html = (
        f'<footer><a href="{BASE_URL}/orcamento-diagnostico">Solicitar orçamento</a>'
        f'<a href="{BASE_URL}/servicos/auditoria-seo-tecnica">Auditoria SEO</a></footer>'
    )
    return (
        f"<!doctype html><html lang=\"pt-BR\"><head><meta charset=\"utf-8\">"
        f"<title>{title}</title>{jsonld_tag}</head><body>"
        f"<header><nav>{nav_html}</nav></header>"
        f"<main><article><h1>{h1}</h1>{author_block}{img_block}{''.join(body_blocks)}</article></main>"
        f"{footer_html}</body></html>"
    )


def _pilot_catalog() -> list[dict[str, Any]]:
    """Define 21 URLs realistas em pt-BR cobrindo 3 clusters + utilidades + armadilhas."""
    return [
        # ---------------- CLUSTER 1: MIGRAÇÃO WORDPRESS ----------------
        {
            "slug": "/guias/migracao-wordpress-sem-perder-trafego",
            "title": "Guia de migração WordPress sem perder tráfego orgânico",
            "h1": "Guia de migração WordPress sem perder tráfego orgânico",
            "template": "editorial_guide",
            "page_role": "guide",
            "cluster_id": "cluster_migracao_wp",
            "status": 200,
            "indexable": True,
            "robots": "index,follow",
            "canonical": "",
            "depth": 2,
            "gsc": (42000, 2850, 4.1, "migracao wordpress seo|troca de dominio perda trafego|redirects 301 wordpress"),
            "ga4": (3100, 2150, 18, 190, 0.34),
            "biz": ("Migração SEO WordPress", "b2b", 4800.0, 2, "José SEO Ayres", "Especialista em SEO Técnico", "2026-10-15"),
            "sections": [
                (
                    "Introdução ao escopo de migração",
                    "Neste guia você vai aprender os fundamentos de planejamento para mudar um site WordPress de infraestrutura sem comprometer a indexação. Este artigo foi estruturado para líderes técnicos e equipes editoriais que precisam reduzir riscos operacionais.",
                ),
                (
                    "Perda de tráfego após a troca de domínio",
                    "A causa mais frequente de perda de tráfego após a troca de domínio em WordPress é o mapeamento incompleto de redirecionamentos 301, cadeias longas e URLs antigas respondendo 404. Antes de virar o DNS, a equipe precisa validar cada regra em ambiente de homologação seguindo um passo a passo estruturado de validação de redirects. Muitos times ainda usam o <a href=\""
                    + BASE_URL
                    + "/antigo-checklist-redirects\">checklist antigo de redirects</a> ou consultam o <a href=\""
                    + BASE_URL
                    + "/guia-dns-antigo\">roteiro legado de DNS</a> que não refletem mais o processo atual.",
                ),
                (
                    "Risco comercial e previsibilidade para diretoria",
                    "Quando o diretor comercial questiona o risco comercial de migrar um portal com alta receita orgânica, promessas genéricas não bastam. É indispensável apresentar um caso real documentado com metodologia, amostra de URLs monitoradas, limitações encontradas e curva real de recuperação de tráfego e leads após o corte.",
                ),
                (
                    "Migração para novo domínio ou subpasta",
                    "Uma decisão crítica de arquitetura envolve comparar alternativas entre consolidar o blog em subpasta ou operar em domínio separado. Avaliar os critérios e trade-offs entre domínio versus subpasta evita retrabalho de autoridade e fragmentação de sinal.",
                ),
                (
                    "Quando contratar equipe especializada na migração",
                    "Se a operação envolve dezenas de milhares de URLs, integrações de e-commerce e janela curta de publicação, contratar consultoria especializada em projeto de migração WordPress com equipe dedicada garante governança, testes automatizados e acompanhamento pós-virada.",
                ),
            ],
        },
        {
            "slug": "/checklists/validacao-redirects-301",
            "title": "Checklist de validação de redirects 301 em migrações WordPress",
            "h1": "Checklist de validação de redirects 301 em migrações",
            "template": "editorial_checklist",
            "page_role": "checklist",
            "cluster_id": "cluster_migracao_wp",
            "status": 200,
            "indexable": True,
            "robots": "index,follow",
            "canonical": "",
            "depth": 3,
            "gsc": (18500, 1420, 3.2, "checklist redirects 301|validar redirecionamento migracao|teste 301 screaming frog"),
            "ga4": (1600, 1280, 34, 240, 0.22),
            "biz": ("Migração SEO WordPress", "b2b", 4800.0, 3, "José SEO Ayres", "Especialista em SEO Técnico", "2026-11-02"),
            "sections": [
                (
                    "Matriz de validação antes e depois do DNS",
                    "Valide todos os redirecionamentos 301 em lista no Screaming Frog comparando origem antiga, código HTTP 301 direto sem cadeia, canonical final e ausência de 404. Confirme também parâmetros UTM e regras de trailing slash.",
                ),
                (
                    "Monitoramento de logs nas primeiras 72 horas",
                    "Acompanhe logs do servidor para identificar picos de erro 404 ou 5xx logo após a troca de domínio e acione rapidamente rotinas de troubleshooting de servidor e rastreamento caso o Googlebot encontre gargalos.",
                ),
            ],
        },
        {
            "slug": "/cases/migracao-ecommerce-b2b-recuperacao",
            "title": "Estudo de caso: migração WordPress B2B com recuperação em 28 dias",
            "h1": "Caso real: migração WordPress B2B e recuperação de tráfego",
            "template": "case_study",
            "page_role": "case_study",
            "cluster_id": "cluster_migracao_wp",
            "status": 200,
            "indexable": True,
            "robots": "index,follow",
            "canonical": "",
            "depth": 3,
            "gsc": (6400, 520, 5.4, "case migracao seo wordpress|resultado migracao dominio b2b"),
            "ga4": (780, 650, 42, 130, 0.19),
            "biz": ("Migração SEO WordPress", "b2b", 6200.0, 5, "José SEO Ayres", "Especialista em SEO Técnico", "2026-11-10"),
            "sections": [
                (
                    "Metodologia, amostra e limitações do caso",
                    "Documentamos a migração de 14.200 URLs em WooCommerce B2B com grupo de controle por categoria, medição diária em BigQuery (GSC + GA4) e registro transparente de limitações sazonais. O risco comercial foi mitigado com recuperação de 104% dos leads qualificados em 28 dias.",
                ),
            ],
        },
        {
            "slug": "/comparativos/migracao-dominio-vs-subpasta",
            "title": "Domínio separado vs subpasta em migrações: comparativo técnico",
            "h1": "Migração para domínio separado vs subpasta: como decidir",
            "template": "editorial_comparison",
            "page_role": "comparison",
            "cluster_id": "cluster_migracao_wp",
            "status": 200,
            "indexable": True,
            "robots": "index,follow",
            "canonical": "",
            "depth": 3,
            "gsc": (11200, 810, 4.8, "subpasta vs dominio separado seo|comparativo migracao subdominio"),
            "ga4": (920, 710, 19, 115, 0.27),
            "biz": ("Migração SEO WordPress", "b2b", 4800.0, 2, "Marina Costa", "Arquiteta de Informação", "2026-10-28"),
            "sections": [
                (
                    "Critérios objetivos e trade-offs de arquitetura",
                    "Compare critérios de consolidação de autoridade, governança de CMS, roteamento reverse proxy e impacto em migração quando escolher entre subpasta ou domínio distinto para conteúdos editoriais e ofertas.",
                ),
            ],
        },
        {
            "slug": "/servicos/migracao-seo-wordpress",
            "title": "Consultoria de migração SEO para WordPress e WooCommerce",
            "h1": "Serviço especializado em migração SEO WordPress",
            "template": "commercial_service",
            "page_role": "service",
            "cluster_id": "cluster_migracao_wp",
            "status": 200,
            "indexable": True,
            "robots": "index,follow",
            "canonical": "",
            "depth": 2,
            "gsc": (9400, 680, 3.8, "consultoria migracao wordpress seo|servico migracao site"),
            "ga4": (950, 760, 64, 150, 0.21),
            "biz": ("Migração SEO WordPress", "b2b", 7500.0, 4, "José SEO Ayres", "Especialista em SEO Técnico", "2026-11-20"),
            "sections": [
                (
                    "Escopo da consultoria de migração sem perda de receita",
                    "Nossa equipe dedicada executa inventário de URLs, mapa de redirects 301, validação em homologação, monitoramento de logs e governança pós-lançamento para projetos de migração WordPress com alto impacto comercial.",
                ),
                (
                    "Agende um diagnóstico técnico antes de virar o DNS",
                    "Para estimar cronograma, riscos da sua pilha atual e solicitar diagnóstico comercial sob medida, envie a lista de domínios e data prevista da virada.",
                ),
            ],
        },
        # Armadilhas técnicas do Cluster 1 (301 e 404)
        {
            "slug": "/antigo-checklist-redirects",
            "title": "Checklist antigo de redirects (redirecionado)",
            "h1": "Checklist antigo de redirects",
            "template": "legacy_redirect",
            "page_role": "checklist",
            "cluster_id": "cluster_migracao_wp",
            "status": 301,
            "indexable": False,
            "robots": "index,follow",
            "canonical": BASE_URL + "/checklists/validacao-redirects-301",
            "depth": 4,
            "gsc": (120, 4, 29.0, ""),
            "ga4": (25, 10, 0, 0, 0.8),
            "biz": ("", "b2b", 0.0, 0, "", "", ""),
            "sections": [
                ("Página movida", "Esta URL antiga redireciona permanentemente via HTTP 301 para o checklist atualizado de validação de redirects."),
            ],
        },
        {
            "slug": "/guia-dns-antigo",
            "title": "Roteiro legado de DNS (404)",
            "h1": "Página não encontrada",
            "template": "error_404",
            "page_role": "guide",
            "cluster_id": "cluster_migracao_wp",
            "status": 404,
            "indexable": False,
            "robots": "noindex,nofollow",
            "canonical": "",
            "depth": 5,
            "gsc": (0, 0, 0.0, ""),
            "ga4": (40, 2, 0, 0, 0.96),
            "biz": ("", "b2b", 0.0, 0, "", "", ""),
            "sections": [
                ("Erro 404", "Conteúdo removido: roteiro legado de DNS em migrações não está mais disponível."),
            ],
        },
        # ---------------- CLUSTER 2: AUDITORIA SEO TÉCNICA & CWV ----------------
        {
            "slug": "/guias/auditoria-seo-tecnica-completa",
            "title": "Auditoria SEO técnica completa: rastreamento, indexação e Core Web Vitals",
            "h1": "Guia de auditoria SEO técnica para sites de médio e grande porte",
            "template": "editorial_guide",
            "page_role": "guide",
            "cluster_id": "cluster_auditoria_tecnica",
            "status": 200,
            "indexable": True,
            "robots": "index,follow",
            "canonical": "",
            "depth": 2,
            "gsc": (51000, 3400, 3.9, "auditoria seo tecnica|como fazer auditoria seo|core web vitals seo"),
            "ga4": (3800, 2650, 24, 210, 0.31),
            "biz": ("Auditoria SEO Técnica", "b2b", 5200.0, 3, "José SEO Ayres", "Especialista em SEO Técnico", "2026-11-01"),
            "sections": [
                (
                    "O que é uma auditoria técnica",
                    "Por definição, uma auditoria SEO técnica avalia se os mecanismos de busca conseguem rastrear, renderizar e indexar corretamente as páginas prioritárias. Antes de começar vale alinhar escopo e responsabilidades com engenharia.",
                ),
                (
                    "Gargalos de Core Web Vitals (LCP e INP)",
                    "Templates pesados com JavaScript bloqueante e imagens sem prioridade degradam LCP e INP, elevando o abandono mobile. Para corrigir esses gargalos de forma ordenada, execute um checklist técnico de otimização de Core Web Vitals cobrindo métricas de campo CrUX e diagnóstico de renderização.",
                ),
                (
                    "Quanto custa e qual o investimento esperado",
                    "Uma objeção comum na aprovação interna envolve entender quanto custa uma auditoria SEO técnica, quais variáveis definem o orçamento e qual prazo realista de execução conforme o tamanho do domínio e a complexidade do CMS.",
                ),
                (
                    "Comprovação real de ganho de carregamento",
                    "Muitas páginas prometem redução de tempo de carregamento sem mostrar cenário, amostra nem método de comparação. Documentar provas com métricas reais antes e depois em um estudo de caso de redução de LCP dá transparência técnica à recomendação.",
                ),
                (
                    "Erros de rastreamento e falhas 5xx no servidor",
                    "Quando o Googlebot encontra picos de erro 500, timeouts de servidor e falhas de rastreamento, a cobertura orgânica cai rapidamente. Em vez de acionar o time comercial pelo <a href=\""
                    + BASE_URL
                    + "/orcamento-diagnostico\">formulário de orçamento</a>, a equipe técnica precisa seguir um protocolo de suporte e troubleshooting de erros de servidor e rastreamento.",
                ),
            ],
        },
        {
            "slug": "/quanto-custa-auditoria-seo",
            "title": "Quanto custa uma auditoria SEO técnica? Faixas de preço e escopo",
            "h1": "Quanto custa uma auditoria SEO técnica em 2026",
            "template": "commercial_pricing",
            "page_role": "pricing",
            "cluster_id": "cluster_auditoria_tecnica",
            "status": 200,
            "indexable": True,
            "robots": "index,follow",
            "canonical": "",
            "depth": 2,
            "gsc": (14800, 1290, 2.7, "quanto custa auditoria seo|preco auditoria seo tecnica|valor consultoria seo"),
            "ga4": (1520, 1180, 58, 175, 0.24),
            "biz": ("Auditoria SEO Técnica", "b2b", 5200.0, 3, "José SEO Ayres", "Especialista em SEO Técnico", "2026-11-18"),
            "sections": [
                (
                    "Faixas de investimento, prazo e variáveis de escopo",
                    "Detalhamos quanto custa uma auditoria SEO técnica por porte de domínio (até 5 mil URLs, 50 mil URLs e operações enterprise), prazo médio de entrega, entregáveis verificáveis e critérios para evitar propostas genéricas.",
                ),
                (
                    "Pronto para contratar uma auditoria com plano verificável",
                    "Se você já validou o orçamento e quer contratar a consultoria especializada de auditoria SEO técnica com acompanhamento junto ao time de desenvolvimento, conheça o escopo completo do serviço ou solicite diagnóstico personalizado.",
                ),
            ],
        },
        {
            "slug": "/servicos/auditoria-seo-tecnica",
            "title": "Serviço de Auditoria SEO Técnica com Backlog Verificável",
            "h1": "Serviço de Auditoria SEO Técnica",
            "template": "commercial_service",
            "page_role": "service",
            "cluster_id": "cluster_auditoria_tecnica",
            "status": 200,
            "indexable": True,
            "robots": "index,follow",
            "canonical": "",
            "depth": 2,
            "gsc": (12400, 910, 3.1, "servico auditoria seo|consultoria auditoria seo tecnica"),
            "ga4": (1290, 990, 82, 160, 0.20),
            "biz": ("Auditoria SEO Técnica", "b2b", 5800.0, 5, "José SEO Ayres", "Especialista em SEO Técnico", "2026-11-22"),
            "sections": [
                (
                    "Entregáveis da auditoria SEO técnica profissional",
                    "Nosso serviço de auditoria SEO técnica entrega diagnóstico de rastreamento, indexação, Core Web Vitals, arquitetura de links internos e backlog priorizado por impacto comercial para times de engenharia.",
                ),
                (
                    "Solicite diagnóstico comercial do seu domínio",
                    "Quer contratar nossa equipe dedicada para auditar seu site e priorizar intervenções de alto retorno? Preencha o formulário de orçamento e diagnóstico técnico.",
                ),
            ],
        },
        {
            "slug": "/servicos/auditoria-seo-duplicada-canonical",
            "title": "Auditoria SEO Técnica (Landing de campanha com canonical externo)",
            "h1": "Auditoria SEO Técnica para empresas",
            "template": "commercial_service",
            "page_role": "service",
            "cluster_id": "cluster_auditoria_tecnica",
            "status": 200,
            "indexable": False,
            "robots": "index,follow",
            "canonical": BASE_URL + "/servicos/auditoria-seo-tecnica",
            "depth": 3,
            "gsc": (80, 3, 41.0, ""),
            "ga4": (180, 120, 6, 12, 0.41),
            "biz": ("Auditoria SEO Técnica", "b2b", 5800.0, 0, "", "", ""),
            "sections": [
                ("Landing promocional duplicada", "Página de campanha com canonical apontando para o serviço principal de auditoria SEO técnica."),
            ],
        },
        {
            "slug": "/checklists/otimizacao-core-web-vitals",
            "title": "Checklist de otimização Core Web Vitals (LCP, INP e CLS)",
            "h1": "Checklist prático de Core Web Vitals: LCP, INP e CLS",
            "template": "editorial_checklist",
            "page_role": "checklist",
            "cluster_id": "cluster_auditoria_tecnica",
            "status": 200,
            "indexable": True,
            "robots": "index,follow",
            "canonical": "",
            "depth": 3,
            "gsc": (22100, 1650, 3.5, "checklist core web vitals|otimizar lcp inp|crux diagnostico"),
            "ga4": (1840, 1410, 29, 260, 0.25),
            "biz": ("Auditoria SEO Técnica", "b2b", 5200.0, 4, "José SEO Ayres", "Especialista em Performance Web", "2026-11-05"),
            "sections": [
                (
                    "Passos para corrigir LCP, INP e CLS com dados de campo",
                    "Audite LCP usando fetchpriority e pré-carregamento da imagem principal, reduza tarefas longas para melhorar INP e elimine deslocamentos de layout (CLS) conferindo dados reais do CrUX.",
                ),
            ],
        },
        {
            "slug": "/cases/reducao-lcp-portal-conteudo",
            "title": "Caso documentado: redução de LCP em 42% em portal de alto tráfego",
            "h1": "Estudo de caso: redução de LCP de 4,1s para 2,3s no CrUX",
            "template": "case_study",
            "page_role": "case_study",
            "cluster_id": "cluster_auditoria_tecnica",
            "status": 200,
            "indexable": True,
            "robots": "index,follow",
            "canonical": "",
            "depth": 3,
            "gsc": (5200, 410, 4.9, "case reducao lcp|estudo de caso core web vitals"),
            "ga4": (620, 510, 31, 95, 0.21),
            "biz": ("Auditoria SEO Técnica", "b2b", 5800.0, 6, "José SEO Ayres", "Especialista em Performance Web", "2026-11-14"),
            "sections": [
                (
                    "Cenário, amostra CrUX, método de comparação e resultados",
                    "Apresentamos o cenário completo, amostra de 1,8 milhão de sessões mobile no CrUX, janela de 28 dias, método de comparação controlada e limitações de anúncios terceiros na redução de tempo de carregamento LCP.",
                ),
            ],
        },
        {
            "slug": "/suporte/erros-rastreamento-servidor",
            "title": "Suporte técnico: como corrigir erros 5xx e falhas de rastreamento",
            "h1": "Troubleshooting de erros de servidor 5xx e rastreamento do Googlebot",
            "template": "support_doc",
            "page_role": "support",
            "cluster_id": "cluster_auditoria_tecnica",
            "status": 200,
            "indexable": True,
            "robots": "index,follow",
            "canonical": "",
            "depth": 3,
            "gsc": (13400, 980, 4.0, "erro 5xx googlebot|falha rastreamento servidor|troubleshooting seo"),
            "ga4": (1120, 890, 14, 140, 0.23),
            "biz": ("Suporte Técnico SEO", "b2b", 2200.0, 3, "Rafael Nunes", "Engenheiro de Confiabilidade", "2026-10-30"),
            "sections": [
                (
                    "Diagnóstico de logs, rate limiting e timeouts 500/503",
                    "Protocolo de suporte para diagnosticar falhas 5xx no servidor, regras agressivas de WAF bloqueando rastreamento do Googlebot, gargalos de PHP/banco e recuperação segura da fila de indexação.",
                ),
            ],
        },
        # ---------------- CLUSTER 3: ARQUITETURA, SILOS & LINKAGEM INTERNA ----------------
        {
            "slug": "/guias/arquitetura-silos-linkagem-interna",
            "title": "Arquitetura de silos, hubs temáticos e linkagem interna orientada à jornada",
            "h1": "Arquitetura de silos e linkagem interna orientada ao próximo passo",
            "template": "editorial_guide",
            "page_role": "guide",
            "cluster_id": "cluster_arquitetura_links",
            "status": 200,
            "indexable": True,
            "robots": "index,follow",
            "canonical": "",
            "depth": 2,
            "gsc": (29000, 2100, 3.6, "linkagem interna seo|arquitetura de silos|hubs tematicos"),
            "ga4": (2400, 1790, 21, 185, 0.29),
            "biz": ("Arquitetura SEO & Conteúdo", "b2b", 6500.0, 3, "José SEO Ayres", "Especialista em SEO Técnico", "2026-11-12"),
            "sections": [
                (
                    "Silos rígidos versus hubs temáticos flexíveis",
                    "Um erro recorrente é tratar silos como muros absolutos que impedem ligações úteis entre temas. Vale comparar alternativas entre silos rígidos versus hubs temáticos com pontes justificadas por necessidade explícita do leitor.",
                ),
                (
                    "Como medir cliques internos, GSC e GA4 sem viés",
                    "Depois de publicar novos links contextuais, é fundamental medir cliques por origem e destino e cruzar GSC com GA4 no BigQuery no grão correto de URL de entrada e período, sem atribuir consultas agregadas a sessões individuais.",
                ),
                (
                    "Evidência de impacto em leads qualificados B2B",
                    "Para provar à diretoria que reorganizar a linkagem interna gera resultado além de pageviews, compartilhe um estudo de caso de reestruturação de links em SaaS B2B com grupos comparáveis, metodologia e evolução de leads qualificados.",
                ),
                (
                    "Quando estruturar um projeto assistido de arquitetura",
                    "Empresas com centenas de artigos dispersos que desejam contratar consultoria especializada em arquitetura SEO e governança editorial podem acelerar a priorização com backlog verificável e testes controlados.",
                ),
                (
                    "Resumo final de governança",
                    "Em conclusão, links internos funcionam melhor quando operam como rede de decisões auditável e não como contagem mecânica de palavras-chave. Mantenha registros simples de cada alteração publicada.",
                ),
            ],
        },
        {
            "slug": "/comparativos/silos-rigidos-vs-hubs-tematicos",
            "title": "Silos rígidos vs hubs temáticos com pontes: comparativo de arquitetura",
            "h1": "Silos rígidos vs hubs temáticos: qual modelo escolher",
            "template": "editorial_comparison",
            "page_role": "comparison",
            "cluster_id": "cluster_arquitetura_links",
            "status": 200,
            "indexable": True,
            "robots": "index,follow",
            "canonical": "",
            "depth": 3,
            "gsc": (8900, 640, 4.4, "silos rigidos vs hubs|arquitetura seo comparativo"),
            "ga4": (740, 580, 16, 98, 0.26),
            "biz": ("Arquitetura SEO & Conteúdo", "b2b", 6500.0, 2, "Marina Costa", "Arquiteta de Informação", "2026-11-08"),
            "sections": [
                (
                    "Quando manter hierarquia e quando abrir pontes entre clusters",
                    "Comparamos silos rígidos e hubs temáticos em navegação, descoberta de páginas especializadas, pontes justificadas por compatibilidade e manutenção editorial em portais e SaaS.",
                ),
            ],
        },
        {
            "slug": "/guias/medicao-gsc-ga4-bigquery",
            "title": "Como cruzar Search Console e GA4 no BigQuery sem erro de granularidade",
            "h1": "Medição de SEO: cruzando GSC e GA4 no BigQuery",
            "template": "editorial_guide",
            "page_role": "guide",
            "cluster_id": "cluster_arquitetura_links",
            "status": 200,
            "indexable": True,
            "robots": "index,follow",
            "canonical": "",
            "depth": 3,
            "gsc": (16200, 1180, 3.3, "cruzar gsc ga4 bigquery|medir cliques links internos ga4"),
            "ga4": (1390, 1090, 27, 210, 0.24),
            "biz": ("Analytics & SEO", "b2b", 5500.0, 4, "José SEO Ayres", "Especialista em SEO Técnico", "2026-11-16"),
            "sections": [
                (
                    "Junção por URL de entrada e período + eventos de clique interno",
                    "Mostramos passo a passo como instrumentar cliques internos por origem, destino e posição no DOM no GA4 e unir métricas do Search Console no BigQuery no grão compatível de URL de entrada e período.",
                ),
            ],
        },
        {
            "slug": "/cases/reestruturacao-links-saas-b2b",
            "title": "Estudo de caso: reestruturação de links internos em SaaS B2B (+38% leads)",
            "h1": "Caso real: impacto da linkagem contextual em leads qualificados SaaS",
            "template": "case_study",
            "page_role": "case_study",
            "cluster_id": "cluster_arquitetura_links",
            "status": 200,
            "indexable": True,
            "robots": "index,follow",
            "canonical": "",
            "depth": 3,
            "gsc": (4800, 390, 5.1, "case linkagem interna b2b|resultado arquitetura conteudo saas"),
            "ga4": (560, 470, 38, 88, 0.18),
            "biz": ("Arquitetura SEO & Conteúdo", "b2b", 6500.0, 5, "José SEO Ayres", "Especialista em SEO Técnico", "2026-11-19"),
            "sections": [
                (
                    "Desenho experimental com clusters comparáveis e resultados",
                    "Relatamos o experimento com 40 páginas de tratamento e 40 de controle em SaaS B2B, evitando contaminação cruzada entre grupos, medindo cliques internos e comprovando alta de 38% em leads qualificados.",
                ),
            ],
        },
        {
            "slug": "/servicos/arquitetura-seo-conteudo",
            "title": "Consultoria de Arquitetura SEO, Hubs Temáticos e Governança Editorial",
            "h1": "Serviço de Arquitetura SEO e Governança de Conteúdo",
            "template": "commercial_service",
            "page_role": "service",
            "cluster_id": "cluster_arquitetura_links",
            "status": 200,
            "indexable": True,
            "robots": "index,follow",
            "canonical": "",
            "depth": 2,
            "gsc": (7100, 540, 4.2, "consultoria arquitetura seo|governanca editorial seo"),
            "ga4": (680, 550, 51, 90, 0.22),
            "biz": ("Arquitetura SEO & Conteúdo", "b2b", 6500.0, 4, "José SEO Ayres", "Especialista em SEO Técnico", "2026-11-21"),
            "sections": [
                (
                    "Arquitetura de informação orientada à jornada e testes",
                    "Estruturamos clusters, hubs temáticos, inventário de provas E-E-A-T e fila contínua de intervenções verificáveis para transformar conteúdo orgânico em pipeline comercial mensurável.",
                ),
            ],
        },
        # ---------------- DESTINO UX NOINDEX LEGÍTIMO ----------------
        {
            "slug": "/orcamento-diagnostico",
            "title": "Solicitar diagnóstico técnico e orçamento de SEO",
            "h1": "Solicite um diagnóstico técnico do seu site",
            "template": "conversion_form",
            "page_role": "conversion_form",
            "cluster_id": "cluster_conversao",
            "status": 200,
            "indexable": False,
            "robots": "noindex,nofollow",
            "canonical": "",
            "depth": 2,
            "gsc": (0, 0, 0.0, ""),
            "ga4": (890, 740, 145, 45, 0.17),
            "biz": ("Diagnóstico Comercial", "b2b", 6000.0, 2, "Equipe Comercial", "Pré-vendas Técnico", "2026-11-25"),
            "sections": [
                (
                    "Formulário de diagnóstico e proposta comercial",
                    "Envie seu domínio, objetivo de negócio, prazo desejado e principais desafios técnicos para agendar uma conversa de diagnóstico comercial e receber proposta de consultoria.",
                ),
            ],
        },
        # ---------------- VIZINHOS TEMÁTICOS INÚTEIS (GLOSSÁRIOS RASOS) ----------------
        {
            "slug": "/glossario/o-que-e-wordpress",
            "title": "O que é WordPress? Definição básica do CMS",
            "h1": "O que é WordPress",
            "template": "glossary",
            "page_role": "glossary",
            "cluster_id": "cluster_migracao_wp",
            "status": 200,
            "indexable": True,
            "robots": "index,follow",
            "canonical": "",
            "depth": 3,
            "gsc": (32000, 910, 8.2, "o que e wordpress|definicao wordpress"),
            "ga4": (1100, 420, 1, 20, 0.72),
            "biz": ("", "b2b", 0.0, 0, "Redação", "Glossário", "2025-06-10"),
            "sections": [
                (
                    "Definição introdutória",
                    "WordPress é um sistema de gerenciamento de conteúdo gratuito usado para criar blogs, sites institucionais e lojas virtuais, com temas e plugins para migração, SEO e tráfego.",
                ),
            ],
        },
        {
            "slug": "/glossario/o-que-e-seo",
            "title": "O que é SEO? Significado de Search Engine Optimization",
            "h1": "O que é SEO",
            "template": "glossary",
            "page_role": "glossary",
            "cluster_id": "cluster_auditoria_tecnica",
            "status": 200,
            "indexable": True,
            "robots": "index,follow",
            "canonical": "",
            "depth": 3,
            "gsc": (48000, 1250, 9.1, "o que e seo|significado seo"),
            "ga4": (1500, 510, 2, 25, 0.75),
            "biz": ("", "b2b", 0.0, 0, "Redação", "Glossário", "2025-05-01"),
            "sections": [
                (
                    "Definição básica de SEO",
                    "SEO significa otimização para mecanismos de busca: conjunto de práticas de auditoria técnica, arquitetura de links internos, velocidade Core Web Vitals e conteúdo para melhorar posicionamento orgânico.",
                ),
            ],
        },
    ]


def generate_pilot_dataset(raw_dir: str | Path) -> dict[str, Any]:
    """Cria arquivos realistas do Screaming Frog, HTMLs, GSC/GA4 e 160+ pares rotulados em pt-BR."""
    rdir = Path(raw_dir)
    html_dir = rdir / "html_snapshots"
    html_dir.mkdir(parents=True, exist_ok=True)

    catalog = _pilot_catalog()
    nav_links = [
        (f"{BASE_URL}/guias/migracao-wordpress-sem-perder-trafego", "Migração WordPress"),
        (f"{BASE_URL}/guias/auditoria-seo-tecnica-completa", "Auditoria Técnica"),
        (f"{BASE_URL}/guias/arquitetura-silos-linkagem-interna", "Arquitetura SEO"),
        (f"{BASE_URL}/servicos/auditoria-seo-tecnica", "Serviços"),
        (f"{BASE_URL}/orcamento-diagnostico", "Orçamento"),
    ]

    internal_rows = []
    inlink_rows = []
    biz_rows = []
    gsc_rows = []
    ga4_rows = []
    html_manifest: dict[str, str] = {}

    status_by_url = {f"{BASE_URL}{item['slug']}": item["status"] for item in catalog}
    sections_by_url: dict[str, list[Any]] = {}

    for idx, item in enumerate(catalog):
        url = f"{BASE_URL}{item['slug']}"
        fname = f"page_{idx:02d}_{item['slug'].strip('/').replace('/', '_')}.html"
        author_name = item["biz"][4] if len(item["biz"]) > 4 else ""
        html_content = _build_html(
            item["title"],
            item["h1"],
            item["sections"],
            nav_links,
            author_name=author_name,
            status=item["status"],
        )
        (html_dir / fname).write_text(html_content, encoding="utf-8")
        html_manifest[url] = f"html_snapshots/{fname}"

        _, _, extracted_secs, extracted_edges = extract_sections_from_html(
            snapshot_id="pilot_v1", url=url, html=html_content
        )
        sections_by_url[url] = extracted_secs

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

        word_count = sum(len(s.text_content.split()) for s in extracted_secs)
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
                "Word Count": word_count,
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
        gsc_rows.append(
            {
                "landing_url": url,
                "impressions": imp,
                "clicks": clicks,
                "avg_position": pos,
                "top_queries": top_q,
            }
        )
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

    # Atualiza contagem real de inlinks
    inlink_counts: dict[str, int] = {}
    for row in inlink_rows:
        inlink_counts[row["Destination"]] = inlink_counts.get(row["Destination"], 0) + 1
    for row in internal_rows:
        row["Unique Inlinks"] = inlink_counts.get(row["Address"], 0)

    # Simula baseline realista do Screaming Frog (similaridade em nível de página — costuma ranquear glossários,
    # duplicadas canonical e vizinhos do mesmo tema alto sem distinguir utilidade editorial ou elegibilidade)
    sf_baseline_rows = [
        # Cluster 1
        (f"{BASE_URL}/guias/migracao-wordpress-sem-perder-trafego", f"{BASE_URL}/glossario/o-que-e-wordpress", 0.89),
        (f"{BASE_URL}/guias/migracao-wordpress-sem-perder-trafego", f"{BASE_URL}/antigo-checklist-redirects", 0.86),
        (f"{BASE_URL}/guias/migracao-wordpress-sem-perder-trafego", f"{BASE_URL}/servicos/migracao-seo-wordpress", 0.84),
        (f"{BASE_URL}/guias/migracao-wordpress-sem-perder-trafego", f"{BASE_URL}/checklists/validacao-redirects-301", 0.79),
        (f"{BASE_URL}/guias/migracao-wordpress-sem-perder-trafego", f"{BASE_URL}/comparativos/migracao-dominio-vs-subpasta", 0.74),
        (f"{BASE_URL}/guias/migracao-wordpress-sem-perder-trafego", f"{BASE_URL}/cases/migracao-ecommerce-b2b-recuperacao", 0.71),
        # Cluster 2
        (f"{BASE_URL}/guias/auditoria-seo-tecnica-completa", f"{BASE_URL}/glossario/o-que-e-seo", 0.91),
        (f"{BASE_URL}/guias/auditoria-seo-tecnica-completa", f"{BASE_URL}/servicos/auditoria-seo-duplicada-canonical", 0.88),
        (f"{BASE_URL}/guias/auditoria-seo-tecnica-completa", f"{BASE_URL}/servicos/auditoria-seo-tecnica", 0.85),
        (f"{BASE_URL}/guias/auditoria-seo-tecnica-completa", f"{BASE_URL}/quanto-custa-auditoria-seo", 0.81),
        (f"{BASE_URL}/guias/auditoria-seo-tecnica-completa", f"{BASE_URL}/checklists/otimizacao-core-web-vitals", 0.78),
        (f"{BASE_URL}/guias/auditoria-seo-tecnica-completa", f"{BASE_URL}/cases/reducao-lcp-portal-conteudo", 0.72),
        (f"{BASE_URL}/guias/auditoria-seo-tecnica-completa", f"{BASE_URL}/suporte/erros-rastreamento-servidor", 0.69),
        (f"{BASE_URL}/quanto-custa-auditoria-seo", f"{BASE_URL}/servicos/auditoria-seo-duplicada-canonical", 0.90),
        (f"{BASE_URL}/quanto-custa-auditoria-seo", f"{BASE_URL}/servicos/auditoria-seo-tecnica", 0.87),
        (f"{BASE_URL}/quanto-custa-auditoria-seo", f"{BASE_URL}/orcamento-diagnostico", 0.73),
        # Cluster 3
        (f"{BASE_URL}/guias/arquitetura-silos-linkagem-interna", f"{BASE_URL}/glossario/o-que-e-seo", 0.88),
        (f"{BASE_URL}/guias/arquitetura-silos-linkagem-interna", f"{BASE_URL}/servicos/arquitetura-seo-conteudo", 0.83),
        (f"{BASE_URL}/guias/arquitetura-silos-linkagem-interna", f"{BASE_URL}/comparativos/silos-rigidos-vs-hubs-tematicos", 0.77),
        (f"{BASE_URL}/guias/arquitetura-silos-linkagem-interna", f"{BASE_URL}/guias/medicao-gsc-ga4-bigquery", 0.74),
        (f"{BASE_URL}/guias/arquitetura-silos-linkagem-interna", f"{BASE_URL}/cases/reestruturacao-links-saas-b2b", 0.70),
    ]

    pd.DataFrame(internal_rows).to_csv(rdir / "internal_html.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(inlink_rows).to_csv(rdir / "all_inlinks.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(biz_rows).to_csv(rdir / "business_metadata.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(gsc_rows).to_csv(rdir / "gsc_pages.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(ga4_rows).to_csv(rdir / "ga4_landing_pages.csv", index=False, encoding="utf-8-sig")
    # Simula export padrão do GA4 (Page referrer -> Page path), SEM depender de BigQuery
    ga4_transitions = [
        {
            "Page referrer": f"{BASE_URL}/guias/migracao-wordpress-sem-perder-trafego",
            "Page path and screen class": "/servicos/migracao-seo-wordpress",
            "Views": 88,
            "Key events": 9,
            "Bounce rate": 0.21,
        },
        {
            "Page referrer": f"{BASE_URL}/guias/migracao-wordpress-sem-perder-trafego",
            "Page path and screen class": "/antigo-checklist-redirects",
            "Views": 41,
            "Key events": 0,
            "Bounce rate": 0.80,
        },
        {
            "Page referrer": f"{BASE_URL}/guias/auditoria-seo-tecnica-completa",
            "Page path and screen class": "/orcamento-diagnostico",
            "Views": 52,
            "Key events": 0,
            "Bounce rate": 0.72,
        },
        {
            "Page referrer": f"{BASE_URL}/guias/auditoria-seo-tecnica-completa",
            "Page path and screen class": "/servicos/auditoria-seo-tecnica",
            "Views": 96,
            "Key events": 14,
            "Bounce rate": 0.20,
        },
    ]
    pd.DataFrame(ga4_transitions).to_csv(rdir / "navigation_transitions.csv", index=False, encoding="utf-8-sig")

    # Amostras de Render Diff (JS vs HTML) + Ergonomia Fitts/ARIA por template + CrUX de campo
    ux_samples = [
        {
            "template": "editorial_guide",
            "url": f"{BASE_URL}/guias/auditoria-seo-tecnica-completa",
            "raw_html": "<html><body><main><h1>Guia</h1><p>Conteúdo SSR completo.</p><a href='/checklists/otimizacao-core-web-vitals'>CWV</a></main></body></html>",
            "rendered_html": "<html><body><main><h1>Guia</h1><p>Conteúdo SSR completo.</p><a href='/checklists/otimizacao-core-web-vitals'>CWV</a></main></body></html>",
            "interactive_elements": [
                {"tag": "a", "label": "Checklist CWV", "width": 160, "height": 44, "is_primary_cta": False},
                {"tag": "button", "label": "Enviar", "width": 110, "height": 44, "is_primary_cta": True},
            ],
            "axe_violations": [],
        },
        {
            "template": "commercial_service",
            "url": f"{BASE_URL}/servicos/auditoria-seo-tecnica",
            "raw_html": "<html><body><main><h1>Serviço</h1></main></body></html>",
            "rendered_html": "<html><body><main><h1>Serviço</h1><p>" + ("detalhes hidratados via client JS " * 25) + "</p><a href='/orcamento-diagnostico'>Orçamento</a><a href='/cases/reducao-lcp-portal-conteudo'>Case</a><a href='/quanto-custa-auditoria-seo'>Preço</a></main></body></html>",
            "interactive_elements": [
                {"tag": "button", "label": "Solicitar", "width": 90, "height": 34, "is_primary_cta": True},
                {"tag": "div", "role": "button", "label": "Abrir FAQ", "width": 200, "height": 40},
            ],
            "axe_violations": [{"id": "color-contrast", "impact": "serious"}],
        },
    ]
    (rdir / "template_ux_samples.json").write_text(json.dumps(ux_samples, indent=2, ensure_ascii=False), encoding="utf-8")

    crux_rows = [
        {"url": f"{BASE_URL}/guias/auditoria-seo-tecnica-completa", "form_factor": "PHONE", "lcp_p75_ms": 2150, "inp_p75_ms": 145, "cls_p75": 0.04},
        {"url": f"{BASE_URL}/servicos/auditoria-seo-tecnica", "form_factor": "PHONE", "lcp_p75_ms": 3400, "inp_p75_ms": 240, "cls_p75": 0.14},
        {"url": f"{BASE_URL}/guias/migracao-wordpress-sem-perder-trafego", "form_factor": "PHONE", "lcp_p75_ms": 4300, "inp_p75_ms": 190, "cls_p75": 0.08},
    ]
    pd.DataFrame(crux_rows).to_csv(rdir / "crux_metrics.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(
        sf_baseline_rows,
        columns=["Address", "Closest Semantically Similar Address", "Semantic Similarity Score"],
    ).to_csv(rdir / "semantically_similar.csv", index=False, encoding="utf-8-sig")
    (rdir / "html_manifest.json").write_text(json.dumps(html_manifest, indent=2, ensure_ascii=False), encoding="utf-8")

    # Gera amostra rotulada pt-BR com 160+ pares (trecho -> destino) cobrindo positivos, vizinhos inúteis,
    # destinos inelegíveis e seções autossuficientes ('__NONE__'), dividida estritamente por cluster (train vs test).
    labels = _build_pilot_labels(catalog, sections_by_url)
    return {
        "raw_dir": str(rdir),
        "pages_count": len(internal_rows),
        "edges_count": len(inlink_rows),
        "sections_count": sum(len(v) for v in sections_by_url.values()),
        "labels": labels,
    }


def _build_pilot_labels(
    catalog: list[dict[str, Any]],
    sections_by_url: dict[str, list[Any]],
) -> list[EvaluationLabelRecord]:
    """Constrói 165+ julgamentos editoriais realistas em pt-BR para avaliação offline (Precision@5 / nDCG@10)."""
    # Mapa de ouro: (source_slug, heading_substring) -> lista de (target_slug_or_NONE, grade, relation, neg_type, note)
    gold_rules: list[tuple[str, str, list[tuple[str, int, str, str, str]]]] = [
        # --- Cluster 1 (split=test) ---
        (
            "/guias/migracao-wordpress-sem-perder-trafego",
            "Introdução ao escopo",
            [
                ("__NONE__", 3, "nenhum_link", "self_contained_no_link", "Abertura autossuficiente: não inserir link precoce."),
                ("/glossario/o-que-e-wordpress", 0, "nenhum_link", "thematic_neighbor_useless", "Glossário raso para audiência técnica."),
                ("/servicos/migracao-seo-wordpress", 0, "nenhum_link", "thematic_neighbor_useless", "Pitch comercial precoce na introdução."),
                ("/orcamento-diagnostico", 0, "nenhum_link", "target_ineligible", "Noindex inelegível no modo SEO e precoce."),
            ],
        ),
        (
            "/guias/migracao-wordpress-sem-perder-trafego",
            "Perda de tráfego após a troca de domínio",
            [
                ("/checklists/validacao-redirects-301", 3, "explica", "", "Próximo passo exato: checklist operacional de redirects 301."),
                ("/suporte/erros-rastreamento-servidor", 1, "leva_ao_suporte", "", "Complemento útil apenas se ocorrerem falhas de servidor."),
                ("/antigo-checklist-redirects", 0, "nenhum_link", "target_ineligible", "URL antiga em 301 — erro comum do baseline."),
                ("/guia-dns-antigo", 0, "nenhum_link", "target_ineligible", "URL quebrada 404."),
                ("/glossario/o-que-e-wordpress", 0, "nenhum_link", "thematic_neighbor_useless", "Vizinho temático sem utilidade para validar 301."),
                ("/orcamento-diagnostico", 0, "nenhum_link", "target_ineligible", "Empurra orçamento em vez de resolver a validação técnica."),
            ],
        ),
        (
            "/guias/migracao-wordpress-sem-perder-trafego",
            "Risco comercial e previsibilidade",
            [
                ("/cases/migracao-ecommerce-b2b-recuperacao", 3, "comprova", "", "Comprova mitigação de risco com amostra, metodologia e limitações."),
                ("/servicos/migracao-seo-wordpress", 1, "leva_a_oferta", "", "Aceitável secundariamente, mas o leitor busca prova primeiro."),
                ("/glossario/o-que-e-wordpress", 0, "nenhum_link", "thematic_neighbor_useless", "Não comprova risco comercial."),
                ("/orcamento-diagnostico", 0, "nenhum_link", "target_ineligible", "Não substitui evidência documentada."),
            ],
        ),
        (
            "/guias/migracao-wordpress-sem-perder-trafego",
            "Migração para novo domínio ou subpasta",
            [
                ("/comparativos/migracao-dominio-vs-subpasta", 3, "compara", "", "Responde diretamente aos trade-offs domínio vs subpasta."),
                ("/comparativos/silos-rigidos-vs-hubs-tematicos", 1, "compara", "", "Tema arquitetural tangente, mas não resolve domínio vs subpasta."),
                ("/glossario/o-que-e-wordpress", 0, "nenhum_link", "thematic_neighbor_useless", "Glossário não ajuda a decidir arquitetura."),
                ("/antigo-checklist-redirects", 0, "nenhum_link", "target_ineligible", "Destino redirecionado 301."),
            ],
        ),
        (
            "/guias/migracao-wordpress-sem-perder-trafego",
            "Quando contratar equipe especializada",
            [
                ("/servicos/migracao-seo-wordpress", 3, "leva_a_oferta", "", "Trecho com sinal explícito de prontidão comercial para migração."),
                ("/cases/migracao-ecommerce-b2b-recuperacao", 2, "comprova", "", "Bom apoio de prova antes da contratação."),
                ("/glossario/o-que-e-wordpress", 0, "nenhum_link", "thematic_neighbor_useless", "Irrelevante no momento de contratação."),
                ("/orcamento-diagnostico", 0, "nenhum_link", "target_ineligible", "Noindex no modo SEO (válido apenas em UX)."),
            ],
        ),
        (
            "/checklists/validacao-redirects-301",
            "Monitoramento de logs nas primeiras 72 horas",
            [
                ("/suporte/erros-rastreamento-servidor", 3, "leva_ao_suporte", "", "Ponte justificada entre silos para troubleshooting 5xx/rastreamento."),
                ("/cases/migracao-ecommerce-b2b-recuperacao", 1, "comprova", "", "Referência complementar de monitoramento."),
                ("/glossario/o-que-e-seo", 0, "nenhum_link", "thematic_neighbor_useless", "Glossário inútil para análise de logs."),
                ("/guia-dns-antigo", 0, "nenhum_link", "target_ineligible", "URL 404."),
            ],
        ),
        # --- Cluster 2 (split=test) ---
        (
            "/guias/auditoria-seo-tecnica-completa",
            "O que é uma auditoria técnica",
            [
                ("__NONE__", 3, "nenhum_link", "self_contained_no_link", "Definição introdutória autossuficiente."),
                ("/glossario/o-que-e-seo", 0, "nenhum_link", "thematic_neighbor_useless", "Glossário redundante."),
                ("/servicos/auditoria-seo-duplicada-canonical", 0, "nenhum_link", "target_ineligible", "Canonical conflitante."),
                ("/servicos/auditoria-seo-tecnica", 0, "nenhum_link", "thematic_neighbor_useless", "Pitch cedo demais."),
            ],
        ),
        (
            "/guias/auditoria-seo-tecnica-completa",
            "Gargalos de Core Web Vitals",
            [
                ("/checklists/otimizacao-core-web-vitals", 3, "explica", "", "Checklist operacional para LCP, INP e CLS."),
                ("/cases/reducao-lcp-portal-conteudo", 2, "comprova", "", "Prova prática de ganho em CrUX."),
                ("/glossario/o-que-e-seo", 0, "nenhum_link", "thematic_neighbor_useless", "Não ajuda a corrigir LCP/INP."),
                ("/servicos/auditoria-seo-duplicada-canonical", 0, "nenhum_link", "target_ineligible", "Canonical conflitante."),
            ],
        ),
        (
            "/guias/auditoria-seo-tecnica-completa",
            "Quanto custa e qual o investimento",
            [
                ("/quanto-custa-auditoria-seo", 3, "resolve_objecao", "", "Responde diretamente faixas de preço, escopo e prazo."),
                ("/servicos/auditoria-seo-tecnica", 2, "leva_a_oferta", "", "Complemento útil após entender faixas de custo."),
                ("/servicos/auditoria-seo-duplicada-canonical", 0, "nenhum_link", "target_ineligible", "Duplicada com canonical externo."),
                ("/glossario/o-que-e-seo", 0, "nenhum_link", "thematic_neighbor_useless", "Irrelevante para preço."),
            ],
        ),
        (
            "/guias/auditoria-seo-tecnica-completa",
            "Comprovação real de ganho de carregamento",
            [
                ("/cases/reducao-lcp-portal-conteudo", 3, "comprova", "", "Entrega cenário, amostra CrUX e método verificável."),
                ("/checklists/otimizacao-core-web-vitals", 1, "explica", "", "Explica técnica, mas não é a prova pedida."),
                ("/glossario/o-que-e-seo", 0, "nenhum_link", "thematic_neighbor_useless", "Sem evidência."),
                ("/servicos/auditoria-seo-duplicada-canonical", 0, "nenhum_link", "target_ineligible", "Canonical externo."),
            ],
        ),
        (
            "/guias/auditoria-seo-tecnica-completa",
            "Erros de rastreamento e falhas 5xx",
            [
                ("/suporte/erros-rastreamento-servidor", 3, "leva_ao_suporte", "", "Resolve exatamente troubleshooting 5xx e Googlebot."),
                ("/orcamento-diagnostico", 0, "nenhum_link", "target_ineligible", "Link errado atual: empurra orçamento em erro de servidor."),
                ("/glossario/o-que-e-seo", 0, "nenhum_link", "thematic_neighbor_useless", "Vizinho temático raso."),
                ("/guia-dns-antigo", 0, "nenhum_link", "target_ineligible", "URL quebrada 404."),
            ],
        ),
        (
            "/quanto-custa-auditoria-seo",
            "Pronto para contratar uma auditoria",
            [
                ("/servicos/auditoria-seo-tecnica", 3, "leva_a_oferta", "", "Próximo passo natural do leitor que já entendeu o preço."),
                ("/cases/reducao-lcp-portal-conteudo", 2, "comprova", "", "Reforça confiança na decisão."),
                ("/servicos/auditoria-seo-duplicada-canonical", 0, "nenhum_link", "target_ineligible", "Canonical conflitante."),
                ("/glossario/o-que-e-seo", 0, "nenhum_link", "thematic_neighbor_useless", "Irrelevante para contratação."),
            ],
        ),
        # --- Cluster 3 (split=train para calibração separada por cluster!) ---
        (
            "/guias/arquitetura-silos-linkagem-interna",
            "Silos rígidos versus hubs temáticos",
            [
                ("/comparativos/silos-rigidos-vs-hubs-tematicos", 3, "compara", "", "Comparativo direto entre silos rígidos e hubs."),
                ("/servicos/arquitetura-seo-conteudo", 1, "leva_a_oferta", "", "Secundário: leitor ainda avalia modelo."),
                ("/glossario/o-que-e-seo", 0, "nenhum_link", "thematic_neighbor_useless", "Glossário genérico."),
                ("/antigo-checklist-redirects", 0, "nenhum_link", "target_ineligible", "URL 301."),
            ],
        ),
        (
            "/guias/arquitetura-silos-linkagem-interna",
            "Como medir cliques internos, GSC e GA4",
            [
                ("/guias/medicao-gsc-ga4-bigquery", 3, "explica", "", "Explica exatamente junção GSC+GA4 em BigQuery e eventos internos."),
                ("/cases/reestruturacao-links-saas-b2b", 2, "comprova", "", "Mostra medição aplicada em experimento real."),
                ("/glossario/o-que-e-seo", 0, "nenhum_link", "thematic_neighbor_useless", "Não aborda GA4 nem BigQuery."),
                ("/servicos/auditoria-seo-duplicada-canonical", 0, "nenhum_link", "target_ineligible", "Canonical externo."),
            ],
        ),
        (
            "/guias/arquitetura-silos-linkagem-interna",
            "Evidência de impacto em leads qualificados",
            [
                ("/cases/reestruturacao-links-saas-b2b", 3, "comprova", "", "Comprova impacto em leads B2B com grupo de controle."),
                ("/servicos/arquitetura-seo-conteudo", 1, "leva_a_oferta", "", "Oferta relacionada, mas não é a evidência."),
                ("/glossario/o-que-e-seo", 0, "nenhum_link", "thematic_neighbor_useless", "Sem prova."),
                ("/orcamento-diagnostico", 0, "nenhum_link", "target_ineligible", "Noindex SEO."),
            ],
        ),
        (
            "/guias/arquitetura-silos-linkagem-interna",
            "Quando estruturar um projeto assistido",
            [
                ("/servicos/arquitetura-seo-conteudo", 3, "leva_a_oferta", "", "Intenção explícita de consultoria de arquitetura."),
                ("/cases/reestruturacao-links-saas-b2b", 2, "comprova", "", "Prova de suporte à oferta."),
                ("/glossario/o-que-e-seo", 0, "nenhum_link", "thematic_neighbor_useless", "Irrelevante."),
                ("/guia-dns-antigo", 0, "nenhum_link", "target_ineligible", "URL 404."),
            ],
        ),
        (
            "/guias/arquitetura-silos-linkagem-interna",
            "Resumo final de governança",
            [
                ("__NONE__", 3, "nenhum_link", "self_contained_no_link", "Conclusão autossuficiente sem necessidade de link."),
                ("/glossario/o-que-e-seo", 0, "nenhum_link", "thematic_neighbor_useless", "Não agregar ruído na conclusão."),
                ("/servicos/arquitetura-seo-conteudo", 0, "nenhum_link", "thematic_neighbor_useless", "Evitar CTA forçado em parágrafo conclusivo."),
            ],
        ),
    ]

    # Expande sistematicamente negativos cruzados de outros clusters para atingir 160+ pares bem balanceados
    all_distractor_targets = [
        f"{BASE_URL}/glossario/o-que-e-wordpress",
        f"{BASE_URL}/glossario/o-que-e-seo",
        f"{BASE_URL}/antigo-checklist-redirects",
        f"{BASE_URL}/guia-dns-antigo",
        f"{BASE_URL}/servicos/auditoria-seo-duplicada-canonical",
        f"{BASE_URL}/orcamento-diagnostico",
        f"{BASE_URL}/cases/migracao-ecommerce-b2b-recuperacao",
        f"{BASE_URL}/cases/reducao-lcp-portal-conteudo",
        f"{BASE_URL}/cases/reestruturacao-links-saas-b2b",
        f"{BASE_URL}/checklists/validacao-redirects-301",
        f"{BASE_URL}/checklists/otimizacao-core-web-vitals",
        f"{BASE_URL}/comparativos/migracao-dominio-vs-subpasta",
        f"{BASE_URL}/comparativos/silos-rigidos-vs-hubs-tematicos",
    ]

    meta_by_url = {f"{BASE_URL}{item['slug']}": item for item in catalog}
    labels: list[EvaluationLabelRecord] = []
    seen_pairs: set[tuple[str, str]] = set()

    for src_slug, heading_key, target_specs in gold_rules:
        src_url = f"{BASE_URL}{src_slug}"
        src_meta = meta_by_url[src_url]
        cluster_id = src_meta["cluster_id"]
        split = "train" if cluster_id == "cluster_arquitetura_links" else "test"

        matching_sec = next(
            (s for s in sections_by_url.get(src_url, []) if heading_key.lower() in s.heading_path.lower()),
            None,
        )
        if not matching_sec:
            continue

        for tgt_slug, grade, rel, neg_type, note in target_specs:
            tgt_url = "__NONE__" if tgt_slug == "__NONE__" else f"{BASE_URL}{tgt_slug}"
            pair_key = (matching_sec.section_uid, tgt_url)
            if pair_key in seen_pairs:
                continue
            seen_pairs.add(pair_key)
            lid = "lbl_" + hashlib.sha1(f"{matching_sec.section_uid}|{tgt_url}".encode("utf-8")).hexdigest()[:12]
            labels.append(
                EvaluationLabelRecord(
                    label_id=lid,
                    site_domain=BASE_DOMAIN,
                    source_url=src_url,
                    source_template=src_meta["template"],
                    section_uid=matching_sec.section_uid,
                    heading_path=matching_sec.heading_path,
                    excerpt=matching_sec.text_content,
                    target_url=tgt_url,
                    relevance_grade=grade,
                    expected_relation=rel,  # type: ignore[arg-type]
                    negative_type=neg_type,
                    eligibility_mode="seo",
                    split=split,  # type: ignore[arg-type]
                    cluster_id=cluster_id,
                    annotator="pilot_editorial_gold",
                    notes=note,
                )
            )

        # Completa negativos explícitos de outros clusters / inelegíveis para cada seção (10 pares por seção -> ~170 pares)
        for dist_url in all_distractor_targets:
            if dist_url == src_url:
                continue
            pair_key = (matching_sec.section_uid, dist_url)
            if pair_key in seen_pairs:
                continue
            if len([l for l in labels if l.section_uid == matching_sec.section_uid]) >= 10:
                break
            seen_pairs.add(pair_key)
            dist_meta = meta_by_url[dist_url]
            is_inelig = dist_meta["status"] != 200 or not dist_meta["indexable"]
            neg = "target_ineligible" if is_inelig else "thematic_neighbor_useless"
            lid = "lbl_" + hashlib.sha1(f"{matching_sec.section_uid}|{dist_url}".encode("utf-8")).hexdigest()[:12]
            labels.append(
                EvaluationLabelRecord(
                    label_id=lid,
                    site_domain=BASE_DOMAIN,
                    source_url=src_url,
                    source_template=src_meta["template"],
                    section_uid=matching_sec.section_uid,
                    heading_path=matching_sec.heading_path,
                    excerpt=matching_sec.text_content,
                    target_url=dist_url,
                    relevance_grade=0,
                    expected_relation="nenhum_link",
                    negative_type=neg,
                    eligibility_mode="seo",
                    split=split,  # type: ignore[arg-type]
                    cluster_id=cluster_id,
                    annotator="pilot_editorial_gold",
                    notes="Negativo explícito de controle (inelegível ou fora do próximo passo editorial).",
                )
            )

    # Adiciona 2 casos explícitos no modo UX onde /orcamento-diagnostico (noindex) É o destino certo!
    for svc_slug, heading_key in [
        ("/servicos/migracao-seo-wordpress", "Agende um diagnóstico"),
        ("/servicos/auditoria-seo-tecnica", "Solicite diagnóstico comercial"),
    ]:
        src_url = f"{BASE_URL}{svc_slug}"
        src_meta = meta_by_url[src_url]
        sec = next(
            (s for s in sections_by_url.get(src_url, []) if heading_key.lower() in s.heading_path.lower()),
            None,
        )
        if sec:
            tgt_url = f"{BASE_URL}/orcamento-diagnostico"
            lid = "lbl_" + hashlib.sha1(f"{sec.section_uid}|{tgt_url}|ux".encode("utf-8")).hexdigest()[:12]
            labels.append(
                EvaluationLabelRecord(
                    label_id=lid,
                    site_domain=BASE_DOMAIN,
                    source_url=src_url,
                    source_template=src_meta["template"],
                    section_uid=sec.section_uid,
                    heading_path=sec.heading_path,
                    excerpt=sec.text_content,
                    target_url=tgt_url,
                    relevance_grade=3,
                    expected_relation="leva_a_oferta",
                    negative_type="",
                    eligibility_mode="ux",
                    split="test",
                    cluster_id=src_meta["cluster_id"],
                    annotator="pilot_editorial_gold",
                    notes="Destino noindex permitido e desejável no modo UX (formulário de diagnóstico).",
                )
            )

    return labels


def build_pilot_taxonomy(pages: list[PageRecord]) -> tuple[list[TaxonomyConcept], list[ConceptAssignment]]:
    """Constrói vocabulário controlado SKOS mínimo + atribuições editoriais aprovadas do piloto."""
    concepts = [
        TaxonomyConcept(
            concept_id="con_seo_tecnico",
            pref_label="SEO Técnico",
            alt_labels=["auditoria seo técnica", "rastreamento", "indexação", "googlebot"],
            broader_ids=[],
            related_ids=["con_migracao_wp", "con_core_web_vitals", "con_arquitetura_links"],
            editorial_owner="José SEO Ayres",
            status="approved",
            hub_url=f"{BASE_URL}/guias/auditoria-seo-tecnica-completa",
        ),
        TaxonomyConcept(
            concept_id="con_migracao_wp",
            pref_label="Migração WordPress",
            alt_labels=["migração wordpress", "troca de domínio", "redirects 301", "subpasta"],
            broader_ids=["con_seo_tecnico"],
            related_ids=["con_arquitetura_links"],
            editorial_owner="José SEO Ayres",
            status="approved",
            hub_url=f"{BASE_URL}/guias/migracao-wordpress-sem-perder-trafego",
        ),
        TaxonomyConcept(
            concept_id="con_core_web_vitals",
            pref_label="Core Web Vitals",
            alt_labels=["lcp", "inp", "cls", "crux", "tempo de carregamento"],
            broader_ids=["con_seo_tecnico"],
            related_ids=[],
            editorial_owner="José SEO Ayres",
            status="approved",
            hub_url=f"{BASE_URL}/checklists/otimizacao-core-web-vitals",
        ),
        TaxonomyConcept(
            concept_id="con_arquitetura_links",
            pref_label="Arquitetura e Linkagem Interna",
            alt_labels=["silos", "hubs temáticos", "linkagem interna", "governança editorial"],
            broader_ids=["con_seo_tecnico"],
            related_ids=["con_medicao_seo"],
            editorial_owner="Marina Costa",
            status="approved",
            hub_url=f"{BASE_URL}/guias/arquitetura-silos-linkagem-interna",
        ),
        TaxonomyConcept(
            concept_id="con_medicao_seo",
            pref_label="Medição GSC e GA4",
            alt_labels=["bigquery", "search console", "ga4", "cliques internos"],
            broader_ids=["con_seo_tecnico"],
            related_ids=["con_arquitetura_links"],
            editorial_owner="José SEO Ayres",
            status="approved",
            hub_url=f"{BASE_URL}/guias/medicao-gsc-ga4-bigquery",
        ),
    ]

    # Atribui classificação editorial aprovada para os núcleos principais (deixando propositalmente
    # algumas páginas sem atribuição editorial para exercitar o detector de desacordos SKOS × Modelo)
    editorial_map: dict[str, str] = {
        f"{BASE_URL}/guias/migracao-wordpress-sem-perder-trafego": "con_migracao_wp",
        f"{BASE_URL}/checklists/validacao-redirects-301": "con_migracao_wp",
        f"{BASE_URL}/cases/migracao-ecommerce-b2b-recuperacao": "con_migracao_wp",
        f"{BASE_URL}/comparativos/migracao-dominio-vs-subpasta": "con_migracao_wp",
        f"{BASE_URL}/servicos/migracao-seo-wordpress": "con_migracao_wp",
        f"{BASE_URL}/guias/auditoria-seo-tecnica-completa": "con_seo_tecnico",
        f"{BASE_URL}/quanto-custa-auditoria-seo": "con_seo_tecnico",
        f"{BASE_URL}/servicos/auditoria-seo-tecnica": "con_seo_tecnico",
        f"{BASE_URL}/checklists/otimizacao-core-web-vitals": "con_core_web_vitals",
        f"{BASE_URL}/cases/reducao-lcp-portal-conteudo": "con_core_web_vitals",
        f"{BASE_URL}/guias/arquitetura-silos-linkagem-interna": "con_arquitetura_links",
        f"{BASE_URL}/comparativos/silos-rigidos-vs-hubs-tematicos": "con_arquitetura_links",
        f"{BASE_URL}/cases/reestruturacao-links-saas-b2b": "con_arquitetura_links",
        f"{BASE_URL}/servicos/arquitetura-seo-conteudo": "con_arquitetura_links",
        # /guias/medicao-gsc-ga4-bigquery e /suporte/erros-rastreamento-servidor ficam propositalmente
        # sem atribuição editorial para o auditor detectar 'missing_editorial_classification'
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

