# ADR-0012 — Stock baseado em movimentos

- **Estado**: Aceite (2026-11-18) · **Data**: 2026-11-18 · **Fase**: 0

## Decisão
- `StockMovement` é imutável e é a fonte de verdade.
- `StockLevel.quantity` é uma cache actualizada na mesma transacção, sob `select_for_update`.
- Correcções fazem-se por movimento inverso.
- Uma transferência são dois movimentos ligados por `transfer_group_id`.
- O custo médio ponderado é recalculado nas entradas.
- Teste de consistência obrigatório: soma dos movimentos = `StockLevel`.
