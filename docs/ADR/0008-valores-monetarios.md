# ADR-0008 — Valores monetários e impostos

- **Estado**: Aceite (2026-11-18) · **Data**: 2026-11-18 · **Fase**: 0

## Decisão
- `Decimal` em todo o backend; `NUMERIC(16,2)`; arredondamento `ROUND_HALF_UP` por linha e depois soma.
- Moeda definida por empresa (`TenantSettings.currency = AOA`); sem multi-moeda na v1.
- Taxa de IVA configurável por empresa/oficina e gravada em cada linha (snapshot); nunca escrita no código (taxa geral actual de 14 %, a confirmar).
- A API envia valores como string decimal; o frontend formata, mas não calcula totais oficiais.
