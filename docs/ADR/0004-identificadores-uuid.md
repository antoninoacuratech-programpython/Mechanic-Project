# ADR-0004 — Identificadores UUID

- **Estado**: Aceite (2026-11-18) · **Data**: 2026-11-18 · **Fase**: 0

## Contexto
A especificação exige UUID como identificador público.

## Alternativas
- **A. Chave primária UUID**: um único identificador, nada sequencial exposto. Índices cerca de 2x maiores; inserções menos locais (uuid4).
- **B. Chave primária `bigint` interna + campo `uuid` público**: índices menores e joins mais rápidos, mas dois identificadores, risco de expor o interno e mais código nos serializers.

## Decisão
**A**, com `uuid4` gerado pela aplicação. Para o volume previsto (dezenas de milhares de registos por tenant) o impacto no desempenho é aceitável. Os números legíveis (OS, orçamentos) são campos próprios gerados por `DocumentSequence`. Pode adoptar-se UUIDv7 quando for suportado nativamente pela versão de Python/Django usada, sem alteração de esquema.

## Consequências
Todas as FKs são UUID; os URLs nunca revelam volumes de negócio.
