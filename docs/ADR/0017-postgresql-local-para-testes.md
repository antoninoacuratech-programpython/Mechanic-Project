# ADR-0017 — PostgreSQL local para a suite de testes

- **Estado**: Aceite (2026-11-19, pedido do cliente) · **Data**: 2026-11-19 · **Fase**: 2

## Contexto
Com a BD de testes no Neon (us-east-2), a suite do backend demora ~30 minutos e três execuções completas foram invalidadas por cortes de internet do PC de desenvolvimento (falhas de DNS, porta 5432 recusada, ligação fechada a meio). Os testes que correram passaram, mas a Fase 2 não pode ser fechada sem uma execução limpa.

## Alternativas
- **A. Continuar no Neon** — sem instalação; lento e dependente da rede.
- **B. PostgreSQL local nativo (Windows) só para testes** — instalação única; rápido, sem internet; o Neon continua a ser a BD de desenvolvimento.
- **C. Docker** — referência do projecto, mas bloqueado pelo WSL 2 neste PC.
- **D. SQLite nos testes** — rejeitada (08 §5: constraints parciais, `select_for_update` e índices dependem do PostgreSQL).

## Decisão
**B**, mantendo **C** como alternativa quando o Docker funcionar:
- Variável opcional `TEST_DATABASE_URL` (apenas em `backend/.env`, nunca no git). Quando definida, `config/settings/test.py` usa-a em vez de `DATABASE_URL`, com `CONN_MAX_AGE=0` e `connect_timeout=5`.
- O utilizador da ligação tem de poder criar bases de dados (o pytest cria e apaga `test_<nome>`); o utilizador `postgres` do instalador serve.
- `backend/scripts/check_test_db.py` mostra que servidor será usado (sem palavras-passe) e verifica a ligação e a permissão antes de correr a suite.
- Sem `TEST_DATABASE_URL`, nada muda (testes no servidor de `DATABASE_URL`).

## Consequências
- A versão local (16 ou 17) deve ser ≥ 16 para coincidir com a imagem Docker de referência; o Neon usa 18 — não usar funcionalidades exclusivas da 18.
- A CI futura usará um serviço PostgreSQL próprio, pelo mesmo mecanismo.
