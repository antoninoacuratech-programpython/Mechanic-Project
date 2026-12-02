# ADR-0013 — Auditoria

- **Estado**: Aceite (2026-11-18) · **Data**: 2026-11-18 · **Fase**: 0

## Alternativas
- **A. Modelo próprio `core.AuditLog`**, escrito explicitamente pelos services: controla exactamente o que se regista, sem dependências.
- **B. Biblioteca de histórico automático** (ex.: django-simple-history, django-auditlog): menos código, mas regista tudo (ruído e volume) e é tecnologia adicional.

## Decisão
**A**. Os services chamam `audit(...)` nas operações listadas em `06_SECURITY.md` §6. A tabela é só de inserção. Históricos de negócio específicos (estados da OS) têm tabelas próprias.
