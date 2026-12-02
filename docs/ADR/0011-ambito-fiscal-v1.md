# ADR-0011 — Âmbito fiscal da versão 1.0

- **Estado**: Aceite (2026-11-18; validação jurídica pendente) · **Data**: 2026-11-18 · **Fase**: 0

## Contexto
Em Angola, a emissão de facturas e documentos equivalentes está sujeita a um regime jurídico próprio (Decreto Presidencial n.º 312/18 — *a validar juridicamente*) e exige software certificado pela AGT, com evolução para a facturação electrónica. A certificação implica requisitos técnicos (assinatura de documentos, SAF-T (AO), numeração, imutabilidade) e um processo administrativo.

## Alternativas
- **A. v1 sem factura fiscal**: documentos internos (orçamento, OS, recibo interno) com a menção "Documento não fiscal"; a oficina factura no seu software certificado.
- **B. Integração com um software de facturação certificado** via API (fornecedor a escolher).
- **C. Certificação própria do SysMach**: maior valor comercial, mas maior custo e prazo.

## Decisão
**A** para a v1, desenhando o modelo financeiro para permitir **B** ou **C** mais tarde (snapshots, imutabilidade, numeração). Decisão final antes da Fase 4.
