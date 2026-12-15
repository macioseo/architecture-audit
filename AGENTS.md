# Regras do Projeto — ArchDecision

**Autor:** José SEO Ayres (`maciotaseo@gmail.com` · [https://maciota.com.br](https://maciota.com.br))

## 1. Sincronismo Obrigatório de Manuais (`ISO 9001 Cl. 7.5`)
- Os arquivos `docs/MANUAL_EXECUCAO_JUNIOR.md` e `docs/MANUAL_EXECUCAO_JUNIOR.html` devem permanecer **sempre sincronizados no mesmo commit** (mesmo código `DOC-ARCH-MAN-001`, mesma versão semântica, mesmo histórico de revisões, mesmos arquivos de entrada e comandos).
- O teste `tests/test_v082_manual_sync.py` valida esse sincronismo automaticamente em toda execução de `pytest`.

## 2. Diretrizes Arquiteturais e de Domínio
- Seguir [ARCHITECTURE.md](ARCHITECTURE.md), [docs/STAGES.md](docs/STAGES.md), [docs/SECURITY_REVIEW.md](docs/SECURITY_REVIEW.md) e os ADRs em `docs/adr/` (`0001`–`0005`).
- **Indexabilidade = Entendimento pela Máquina** (`H1 → H2 → H3`, `ALT`/filename de imagens, profundidade/inlinks e *Money Pages* com peso `>= Home` — ADR-0005).
- **Isolamento de Auditorias:** dados reais de clientes nunca entram no Git; usar `E:\Clientes\Neil Patel\Clientes\<Cliente>\Arquitetura\<AAAA-MM>\`.

## 3. Criação de Novo Projeto ou Auditoria (Regra Operacional)
- Sempre que o usuário ordenar a criação de um **novo projeto** ou **nova auditoria** (informando cliente, domínio e/ou período `AAAA-MM`), gerar imediatamente toda a estrutura de pastas, manifesto e recursos necessários para alocação dos arquivos seminais executando:
  ```powershell
  $env:PYTHONPATH = "src"
  python -m archdecision.cli --client "<Cliente>" --period "<AAAA-MM>" init-audit --domain "<dominio>"
  ```
- A estrutura gerada em `E:\Clientes\Neil Patel\Clientes\<Cliente>\Arquitetura\<AAAA-MM>\` deve conter: `raw\`, `raw\html_snapshots\`, `processed\`, `processed\artifacts\`, `processed\deliverables\`, `raw\html_manifest.json`, `raw\html_manifest_template.json`, `raw\business_metadata_template.csv`, `raw\money_pages.txt` e `README_ENTRADA.md`.
