# ADR-0010 — Armazenamento de ficheiros

- **Estado**: Aceite (2026-11-18) · **Data**: 2026-11-18 · **Fase**: 0

## Alternativas
- **A. Volume local**, servido por uma view autenticada + `X-Accel-Redirect` do Nginx: simples; o backup e a escala ficam a cargo do servidor.
- **B. Armazenamento compatível com S3** (AWS S3, MinIO, Wasabi…) com URLs assinadas de curta duração: escalável e durável; tem custo e cria dependência externa.

## Decisão
A em desenvolvimento e no piloto; B preparado por configuração (`STORAGE_BACKEND`). Os metadados ficam em `core.StoredFile` com `tenant`; o acesso passa sempre por verificação de permissão.
