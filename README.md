# SysMach

**Sistema Inteligente de Gestão de Oficinas Mecânicas** — SaaS multi-tenant para oficinas em Angola (Web, Android, iOS).

> **Estado:** Fase 1 — Fundação do Projecto (implementada; ver `docs/10_DEVELOPMENT_PROGRESS.md`).

## Stack
- **Backend:** Python, Django, Django REST Framework, PostgreSQL, Redis, Celery, JWT, OpenAPI.
- **Frontend (Web + mobile):** React Native, Expo, Expo Router, React Native Web, TypeScript, React Native Paper, TanStack Query, React Hook Form, Zod.
- **Infra:** Docker, Docker Compose, Nginx.

## Estrutura do repositório (alvo)

```
MECANICAPRO/
├── backend/          Django (config/, apps/, tests/, requirements/, scripts/)
├── frontend/         Expo (app/, src/, assets/, tests/)
├── docs/             Documentação (fonte de verdade) + ADR/
├── infrastructure/   docker/, nginx/ de produção — Fase 7
├── docker-compose.yml   ambiente de desenvolvimento
├── .gitignore
└── README.md
```

As aplicações Django e as subpastas de `frontend/src/` são criadas apenas quando a sua fase começa (sem pastas vazias). `infrastructure/` só é necessária para produção (Fase 7).

## Executar em desenvolvimento

Pré-requisitos: Docker Desktop, Node.js 20+ e (para correr testes fora do Docker) Python 3.12+.

**Backend (PostgreSQL, Redis, Django, Celery):**

```bash
cp .env.example .env
```

```bash
cp backend/.env.example backend/.env
```

```bash
docker compose up --build
```

- API: http://localhost:8000/api/health/ready/ · Swagger: http://localhost:8000/api/docs/

**Frontend (Web e mobile):**

```bash
cd frontend && cp .env.example .env && npm install && npx expo start
```

Prima `w` para abrir na Web, ou leia o QR code com a app Expo Go. Num telemóvel físico, `EXPO_PUBLIC_API_URL` deve usar o IP do computador na rede local.

**Primeiro acesso:**
1. Criar o Super Administrador (pasta `backend`): `.venv\Scripts\python manage.py createsuperuser`.
2. Entrar na aplicação → **Planos** → criar um plano → **Empresas** → **Registar empresa** → menu da empresa → **Convidar Proprietário**.
3. Em desenvolvimento (`DEBUG`), o link do convite aparece no ecrã; em produção é enviado por e-mail. Abrir o link e criar a conta do Proprietário.

### Alternativa sem Docker (ADR-0015)

Pré-requisitos: Python 3.12+, Node.js 20+ e uma base de dados PostgreSQL acessível (por exemplo, Neon). O Redis é opcional em desenvolvimento.

1. Em `backend/.env` (copiado de `.env.example`): `DATABASE_URL` com o endpoint **directo** do PostgreSQL (no Neon, sem `-pooler`), `DATABASE_CONNECT_TIMEOUT=15`, e `REDIS_URL=` e `CELERY_BROKER_URL=` vazios.
2. Criar o ambiente Python e instalar dependências (uma vez), na pasta `backend`:

```bash
python -m venv .venv
```

```bash
.venv\Scripts\python -m pip install -r requirements/dev.txt
```

3. Aplicar migrations e arrancar a API (na pasta `backend`):

```bash
.venv\Scripts\python manage.py migrate
```

```bash
.venv\Scripts\python manage.py runserver
```

4. Frontend: igual ao modo Docker (acima). O ecrã mostra Redis como "Não configurado" — é o comportamento esperado neste modo.

## Testes e verificações

```bash
docker compose run --rm backend pytest --cov
```

Sem Docker (na pasta `backend`):

```bash
.venv\Scripts\python -m pytest --cov
```

### Testes com PostgreSQL local (recomendado — ADR-0017)

Os testes correm em segundos e sem depender da internet:

1. Instalar o PostgreSQL 16 ou 17 para Windows (instalador oficial: postgresql.org → Download → Windows). Durante a instalação, escolher a palavra-passe do utilizador `postgres` e manter a porta 5432. Não é preciso o Stack Builder.
2. Em `backend/.env`, acrescentar (com a palavra-passe escolhida):
   `TEST_DATABASE_URL=postgres://postgres:A-SUA-PALAVRA-PASSE@127.0.0.1:5432/mecanicapro`
3. Confirmar a ligação (pasta `backend`):

```bash
.venv\Scripts\python scripts\check_test_db.py
```

4. Correr a suite: `.venv\Scripts\python -m pytest --cov`. O Neon continua a ser a base de dados da aplicação em desenvolvimento.

```bash
cd frontend && npm run typecheck && npm test
```

## Documentação — ler antes de cada sessão
1. [docs/00_PROJECT_OVERVIEW.md](docs/00_PROJECT_OVERVIEW.md)
2. [docs/02_FUNCTIONAL_ARCHITECTURE.md](docs/02_FUNCTIONAL_ARCHITECTURE.md)
3. [docs/03_TECHNICAL_ARCHITECTURE.md](docs/03_TECHNICAL_ARCHITECTURE.md)
4. [docs/10_DEVELOPMENT_PROGRESS.md](docs/10_DEVELOPMENT_PROGRESS.md)
5. [docs/ADR/](docs/ADR/README.md) relevantes

Restantes: [requisitos](docs/01_REQUIREMENTS.md) · [base de dados](docs/04_DATABASE_DESIGN.md) · [API](docs/05_API_DOCUMENTATION.md) · [segurança](docs/06_SECURITY.md) · [UI/UX](docs/07_UI_UX_GUIDELINES.md) · [testes](docs/08_TESTING_STRATEGY.md) · [implantação](docs/09_DEPLOYMENT.md) · [changelog](docs/11_CHANGELOG.md)

## Regras de trabalho (resumo)
- Desenvolvimento por fases; não avançar sem aprovação explícita.
- Regras de negócio apenas no backend (`services` / `selectors`); permissões sempre validadas no backend.
- Nenhum acesso cruzado entre empresas: tenant derivado do servidor, testes de isolamento obrigatórios.
- Nenhum segredo no código; nenhuma migration destrutiva sem autorização.
- Cada tarefa termina com testes executados, documentação actualizada e relatório (A–H).

