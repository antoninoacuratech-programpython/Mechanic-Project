# ADR-0015 — Desenvolvimento local sem Docker (Neon + Redis opcional)

- **Estado**: Aceite (2026-11-18, pedido do cliente) · **Data**: 2026-11-18 · **Fase**: 1

## Contexto
O PC de desenvolvimento não consegue executar o Docker Desktop (WSL 2 desactualizado, actualização dependente do cliente). O cliente pediu uma forma de correr o projecto sem Docker e indicou uma base de dados **Neon** (PostgreSQL gerido na nuvem).

## Alternativas
- **A. PostgreSQL nativo no Windows** — mesma base de dados, sem dependência de rede; exige instalação.
- **B. Neon (PostgreSQL gerido)** — zero instalação; é PostgreSQL (mantém ADR-0003 e a estratégia de testes); latência de rede (região us-east-2) e dependência de internet.
- **C. SQLite** — rejeitada: não suporta `select_for_update`, `pg_trgm` nem testes multi-tenant fiáveis.

## Decisão
**B**, escolhida pelo cliente, apenas para **desenvolvimento**:
- `DATABASE_URL` do Neon guardado só em `backend/.env` (ignorado pelo git). Usa-se o endpoint **directo** (sem `-pooler`): o pooler opera em modo transacção (PgBouncer), incompatível com a criação da BD de testes e com cursores do lado do servidor.
- `DATABASE_CONNECT_TIMEOUT=15` (o Neon pode demorar alguns segundos a retomar a computação suspensa).
- **Redis opcional em desenvolvimento**: com `REDIS_URL` vazio, a cache é em memória, as tarefas Celery executam no próprio pedido (`CELERY_TASK_ALWAYS_EAGER`) e `/api/health/ready/` reporta `redis: "not_configured"` sem tornar o sistema indisponível.
- **Produção exige Redis**: `config/settings/prod.py` recusa arrancar sem `REDIS_URL`.
- O Docker Compose continua a ser o ambiente de referência; ambos os modos usam as mesmas definições.

## Consequências
- A versão do PostgreSQL no Neon (18.x) difere da imagem Docker (16). Não usar funcionalidades exclusivas da 18.
- Funcionalidades dependentes de Redis real (rate limiting partilhado, filas assíncronas) só podem ser verificadas com Redis — na Fase 2 o rate limiting do login deve ser testado também com Redis antes de produção.
- Credenciais da BD de desenvolvimento foram partilhadas em conversa: recomenda-se regenerá-las no painel do Neon.
- A localização dos dados de produção (R-10, `09_DEPLOYMENT.md` §1) não é afectada por esta decisão.
