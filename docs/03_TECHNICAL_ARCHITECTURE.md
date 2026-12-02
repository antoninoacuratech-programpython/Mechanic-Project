# 03 — Arquitectura Técnica

## 1. Visão de contexto

```mermaid
flowchart LR
    subgraph Utilizadores
        U1[Equipa da oficina<br/>Web / tablet]
        U2[Mecânicos<br/>Android / iOS]
        U3[Clientes<br/>Portal Web / mobile]
        U4[Super Admin<br/>Web]
    end
    U1 & U2 & U3 & U4 -->|HTTPS| N[Nginx]
    N -->|/api, /admin| API[Django + DRF<br/>Gunicorn]
    N -->|/| WEB[Bundle estático<br/>Expo Web]
    N -->|/media protegido| API
    API --> PG[(PostgreSQL)]
    API --> RD[(Redis)]
    API --> FS[(Armazenamento<br/>de ficheiros)]
    W[Celery worker] --> PG & RD & FS
    B[Celery beat] --> RD
    W -->|SMTP| MAIL[Servidor de e-mail]
    W -.->|futuro, sob aprovação| PUSH[Expo Push / SMS]
```

## 2. Stack e versões alvo

| Camada | Tecnologia | Versão instalada (Fase 1, 2026-11-18)¹ | Papel |
|---|---|---|---|
| Linguagem | Python | 3.12 (imagem Docker) | Backend |
| Framework | Django | 5.2.19 (LTS) | ORM, admin, segurança |
| API | Django REST Framework | 3.18.3 | REST |
| OpenAPI | drf-spectacular | 0.30.0 | Schema e Swagger |
| BD | PostgreSQL | 16 (imagem `postgres:16-alpine`) | Persistência |
| Cache/broker | Redis | 7 (imagem `redis:7-alpine`); cliente 6.4 | Cache, broker Celery, rate limiting |
| Tarefas | Celery (+ beat) | 5.7.0 | Assíncrono e agendado |
| Frontend | Expo SDK / React Native / React / TypeScript | 58 / 0.88.1 / 19.3.0 / 6.0 | Web + Android + iOS |
| Navegação | Expo Router | 58.0.x | Rotas por ficheiros (`frontend/app/`) |
| UI | React Native Paper | 5.15.x | Componentes Material 3 temáveis |
| Dados | TanStack Query | 5.108.x | Cache e sincronização de servidor |
| Formulários | React Hook Form + Zod | a instalar na Fase 2 (primeiro formulário: login) | Formulários e validação de UI |
| Testes frontend | Jest + jest-expo + Testing Library RN | 30 / 58 / 14.1 | Testes unitários e de componentes |
| Infra | Docker, Docker Compose, Nginx | estáveis | Execução e proxy |

¹ Intervalos de versão em `backend/requirements/*.txt`; versões exactas do frontend em `frontend/package-lock.json`. O ambiente local de desenvolvimento usado na Fase 1 tinha Python 3.15; a imagem Docker (referência) usa 3.12.

**Notas de compatibilidade verificadas na Fase 1:**
- TypeScript 6: a opção `baseUrl` está descontinuada e `types` deixou de ser carregado automaticamente — `tsconfig.json` declara `"types": ["jest"]` e usa `paths` sem `baseUrl`.
- Testing Library RN 14: `render` e `fireEvent` são assíncronos (`await`).
- Expo SDK 58: as rotas por omissão vivem em `src/app/`; o projecto mantém `frontend/app/` conforme a especificação §6 (suportado pelo Expo Router).
- psycopg/libpq: sem `connect_timeout`, a ligação a uma BD inacessível pode bloquear indefinidamente — definido `DATABASE_CONNECT_TIMEOUT` (5 s por omissão).

### 2.1 Bibliotecas de suporte propostas — **requerem aprovação**

Estas bibliotecas não são "tecnologias adicionais" de arquitectura, mas implementações padrão de itens obrigatórios da stack. Listam-se para aprovação explícita conforme a regra §3 da especificação.

| Biblioteca | Necessidade | Alternativa |
|---|---|---|
| `djangorestframework-simplejwt` | JWT obrigatório (rotação, blacklist) | Implementação própria — desaconselhada |
| `drf-spectacular` | OpenAPI/Swagger obrigatório | `drf-yasg` (só OpenAPI 2.0) |
| `django-filter` | Filtros nas listagens | Filtros manuais por view |
| `django-cors-headers` | Expo Web em domínio diferente durante desenvolvimento | Proxy Nginx também em dev |
| `psycopg[binary]` 3 | Driver PostgreSQL | psycopg2 |
| `gunicorn` | Servidor WSGI de produção | uWSGI |
| `django-environ` | Leitura tipada de variáveis de ambiente | `os.environ` manual |
| `argon2-cffi` | Hash de palavras-passe Argon2 | PBKDF2 (padrão Django) |
| `django-storages` + `boto3` | Armazenamento S3-compatível em produção | Volume local + backup |
| `pytest`, `pytest-django`, `factory-boy`, `pytest-cov` | Testes | Django TestCase |
| `ruff`, `mypy` (+ `django-stubs`) | Lint/formatação/tipos | flake8 + black |
| `axios` ou `fetch` nativo | Cliente HTTP | Recomenda-se `fetch` + wrapper próprio (sem dependência) |
| `expo-secure-store` | Armazenamento seguro de tokens no mobile (obrigatório na especificação) | — |
| `expo-image-picker`, `expo-image-manipulator` | Fotografias e compressão | — |
| `react-native-svg` + biblioteca de gráficos (ex.: `victory-native` ou `react-native-gifted-charts`) | Gráficos do dashboard Web+mobile | Decidir na Fase 5 (ADR) |
| `jest`, `@testing-library/react-native` | Testes frontend | — |

## 3. Arquitectura do backend

### 3.1 Camadas internas de cada app

```mermaid
flowchart TB
    URL[urls.py] --> V[views.py<br/>ViewSets finos]
    V --> P[permissions.py]
    V --> S1[serializers.py<br/>entrada/saída, validação de formato]
    V -->|escrita| SV[services.py<br/>regras de negócio, transacções, auditoria, eventos]
    V -->|leitura| SL[selectors.py<br/>queries optimizadas, sempre com tenant]
    SV --> M[models.py]
    SL --> M
    SV -->|outro módulo| SV2[services de outro app]
    SV -->|outro módulo| SL2[selectors de outro app]
```

Regras:
1. **Views** não contêm regras de negócio: validam via serializer, chamam um service/selector, devolvem resposta.
2. **Services** recebem argumentos explícitos (`tenant`, `actor`, dados validados), são `@transaction.atomic` quando escrevem em mais de uma tabela, registam auditoria e emitem eventos.
3. **Selectors** recebem sempre `tenant` (e `user` quando aplicam âmbito de oficina) e devolvem querysets com `select_related`/`prefetch_related`.
4. **Models** contêm apenas integridade de dados (constraints, `clean` simples, propriedades derivadas triviais).
5. **Serializers** separados por intenção: `XListSerializer`, `XDetailSerializer`, `XCreateSerializer`, `XUpdateSerializer`, `PortalXSerializer`.

### 3.2 Estrutura de pastas do backend

```
backend/
  config/
    settings/  base.py  dev.py  test.py  prod.py
    urls.py  wsgi.py  asgi.py  celery.py
  apps/
    core/        models.py (abstractos, AuditLog, StoredFile, DocumentSequence)
                 tenancy.py (contexto), permissions.py, pagination.py,
                 exceptions.py, events.py, money.py, viewsets.py
    <app>/       models.py serializers.py views.py urls.py permissions.py
                 services.py selectors.py admin.py tasks.py (se aplicável)
                 tests/ (test_models, test_services, test_api, test_isolation)
  tests/         testes transversais (isolamento global, contratos OpenAPI)
  requirements/  base.txt  dev.txt  prod.txt
  scripts/       entrypoint.sh, wait_for_db, seed de catálogos
```

### 3.3 Multi-tenancy (resumo — detalhe em ADR-0003 e `06_SECURITY.md`)

```mermaid
sequenceDiagram
    participant C as Cliente
    participant A as JWTAuthentication
    participant T as TenantContext
    participant V as TenantScopedViewSet
    participant S as Selector/Service
    C->>A: Authorization: Bearer <access>
    A->>A: valida assinatura, expiração, user activo
    A->>T: membership_id do token
    T->>T: carrega Membership activa → tenant activo, perfil, oficinas
    T->>T: tenant.status == ACTIVA? senão 403 TENANT_SUSPENDED
    V->>S: selector(tenant=request.tenant, user=...)
    S-->>V: queryset filtrado por tenant (+ oficinas)
    V-->>C: resposta
```

Mecanismos (defesa em profundidade):
1. `TenantOwnedModel` (abstracto): campo `tenant` obrigatório, indexado, não editável.
2. O manager padrão **não** filtra automaticamente (filtro implícito esconde erros). Todo o acesso a dados em views passa por `TenantScopedViewSet.get_queryset()` (`apps/accounts/viewsets.py`), que exige empresa activa, chama o selector `scoped_queryset(tenant, membership)` e volta a filtrar por empresa. *Ajuste da Tarefa 2.3:* a classe vive em `accounts` e não em `core`, porque combina contexto de empresa e RBAC (ambos de `accounts`) e `core` não pode depender de `accounts`.
3. `perform_create` injecta `tenant` (e `created_by`) a partir do contexto; nenhum serializer expõe `tenant` como campo de escrita.
4. Campos relacionais usam `TenantScopedRelatedField`, que restringe o queryset ao tenant actual (impede referência a objectos de outro tenant).
5. Constraints de BD: unicidades compostas com `tenant` (ex.: `UNIQUE(tenant, plate)`).
6. Tarefas Celery recebem `tenant_id` explícito e reconstroem o contexto.
7. Teste de isolamento automático gerado para cada endpoint registado no router.
8. **Opção futura**: PostgreSQL Row Level Security como segunda barreira (ADR-0003, alternativa C).

### 3.4 Convenções transversais
- **Identificadores**: chave primária `UUID` (v4) em todas as entidades de domínio (ADR-0004). Números legíveis (OS, orçamentos) são campos separados.
- **Dinheiro**: `DecimalField(max_digits=16, decimal_places=2)`; moeda no `TenantSettings` (AOA); utilitário `core.money` para arredondamento `ROUND_HALF_UP` (ADR-0008).
- **Datas**: `USE_TZ=True`, armazenamento em UTC, `TIME_ZONE` do tenant aplicado na apresentação e nos agregados por dia.
- **Eliminação**: soft delete (`is_active=False` / `archived_at`) para entidades com histórico; eliminação física apenas de rascunhos.
- **Concorrência**: `select_for_update()` em stock, sequências de numeração e saldos; `version` (optimistic locking) em OS e orçamentos para edições concorrentes na UI.
- **Paginação**: `PageNumberPagination` com `page_size` padrão 20, máximo 100.
- **Erros**: formato único (ver `05_API_DOCUMENTATION.md` §4).
- **Idempotência**: cabeçalho `Idempotency-Key` aceite em `POST /payments` e `POST /stock-movements` (protege contra duplo envio em redes instáveis).
- **Ficheiros**: `core.StoredFile` com `tenant`, caminho `tenants/<tenant_uuid>/<módulo>/<uuid>.<ext>`, validação de MIME e tamanho, servido por URL assinada/temporária ou via view autenticada + `X-Accel-Redirect` do Nginx (ADR-0010).

## 4. Arquitectura do frontend

```
frontend/
  app/                       rotas Expo Router (ver 02 §8) — apenas composição de ecrãs
  src/
    components/              UI genérica sem lógica de domínio (Button, DataTable, StatCard, EmptyState…)
    features/<domínio>/      ecrãs, componentes de domínio, hooks de query/mutação, schemas Zod
    services/
      api/client.ts          wrapper fetch: base URL, token, refresh, erros, Idempotency-Key
      api/endpoints.ts       única fonte de URLs
      api/<domínio>.ts       funções tipadas por recurso
      auth/tokenStorage.ts   SecureStore (mobile) / memória + cookie httpOnly (web)
    hooks/                   hooks transversais (useDebounce, useBreakpoint, usePermission)
    contexts/                AuthContext, TenantContext (dados de sessão, não segurança)
    navigation/              guards de rota, mapeamento perfil → experiência
    theme/                   tokens, tema Paper claro/escuro
    types/                   tipos da API (gerados do OpenAPI — ver abaixo)
    utils/                   formatadores (Kz, datas, matrícula)
    constants/
  tests/
```

Decisões:
- **Tipos da API gerados** a partir do schema OpenAPI (`openapi-typescript`, dependência de desenvolvimento — requer aprovação) para evitar divergência manual.
- **TanStack Query** gere todo o estado do servidor; o estado global local limita-se a sessão e preferências (React Context).
- **Validação Zod** replica apenas validações de formato (campos obrigatórios, formatos). Regras de negócio ficam no backend; erros do backend são mapeados para os campos do formulário.
- **Tratamento global de erros**: `401` → refresh único em fila → repetir pedido ou terminar sessão; `403` → ecrã/aviso de acesso negado; `5xx`/rede → toast com nova tentativa.

## 5. Infraestrutura

```mermaid
flowchart TB
    subgraph Host["Servidor (VPS / cloud)"]
        NG[nginx:443] --> BE[backend: gunicorn]
        NG --> ST[/static e bundle web/]
        BE --> DB[(postgres)]
        BE --> RS[(redis)]
        WK[celery-worker] --> DB & RS
        BT[celery-beat] --> RS
        BE & WK --> VOL[(media volume / S3)]
    end
    BK[backup diário pg_dump] --> OFF[(armazenamento externo)]
    DB --> BK
```

Serviços Docker Compose (dev): `db`, `redis`, `backend`, `worker`, `beat`, `frontend` (Expo dev server), `nginx` (opcional em dev). Produção: ver `09_DEPLOYMENT.md`.

## 6. Riscos e problemas identificados

| ID | Risco / problema | Impacto | Prob. | Mitigação / decisão necessária |
|---|---|---|---|---|
| R-01 | **Facturação fiscal em Angola**: a emissão de facturas com valor fiscal exige software certificado pela AGT (regime jurídico das facturas, Decreto Presidencial n.º 312/18, e regras de facturação electrónica em evolução — *a validar juridicamente*). | Alto (legal/comercial) | Alta | v1.0 emite apenas documentos internos não fiscais (orçamento, OS, recibo interno) com aviso explícito. Avaliar na Fase 4: (a) certificação própria, (b) integração com software certificado. ADR-0011. **Decisão do cliente necessária.** |
| R-02 | **IVA**: taxa geral actual de 14 % e regimes (geral, simplificado, exclusão) variam por empresa. | Médio | Alta | Taxa configurável por empresa/linha; nunca codificada. |
| R-03 | **Fuga de dados entre tenants** por esquecimento de filtro. | Crítico | Média | Mecanismos §3.3, testes automáticos por endpoint, revisão obrigatória; RLS como evolução. |
| R-04 | **Conectividade instável** em oficinas e uso de dados móveis. | Alto (UX) | Alta | Paginação, compressão de imagens, retry com idempotência, cache TanStack Query; offline-first fora do âmbito v1 (reavaliar após piloto). |
| R-05 | **React Native Web para backoffice denso** (tabelas grandes, atalhos, impressão). | Médio | Média | Componente `DataTable` próprio responsivo; PDFs gerados no backend; validar protótipo na Fase 1. |
| R-06 | **Contraste da cor laranja** `#FF852D` com texto branco = 2,4:1 (falha WCAG AA). | Médio | Certa | Texto escuro sobre laranja ou laranja só como acento — ver `07_UI_UX_GUIDELINES.md`. |
| R-07 | **Clientes em várias empresas** no portal. | Médio | Média | Modelo `Membership` + `CustomerPortalAccess` por tenant (ADR-0005). |
| R-08 | **Concorrência** em stock, numeração e pagamentos. | Alto | Média | `select_for_update`, constraints, testes de concorrência. |
| R-09 | **Super Admin com acesso total** — risco de abuso e de confiança dos clientes. | Alto | Baixa | Consola separada, acesso a dados do tenant apenas em modo suporte auditado; sem impersonação na v1. |
| R-10 | **Protecção de dados pessoais** (Lei n.º 22/11 de Angola — *a validar*): base legal, retenção, direitos dos titulares. | Alto | Média | Inventário de dados pessoais, consentimento de comunicações, exportação/anonimização de cliente (Fase 7). |
| R-11 | **Notificações SMS/WhatsApp** dependem de fornecedores externos (custo, aprovação). | Médio | Alta | Interface de canal abstracta; e-mail e in-app na v1. |
| R-12 | **Crescimento de âmbito** (16 módulos). | Alto | Alta | Fases rígidas, MVP por fase, critérios de aceitação. |
| R-13 | **Ficheiros/fotografias** crescem rapidamente e contam para quota. | Médio | Alta | Compressão, quota por plano, S3-compatível em produção. |
| R-14 | **Imagem de referência** mostra preços em `R$` no inventário. | Baixo | Certa | Todas as quantias em Kz; corrigir no design final. |
| R-15 | **Pasta raiz** chama-se `GESTAO DE MECANICAS` (espaços), a especificação usa `MECANICAPRO/`. | Baixo | Certa | Espaços no caminho podem causar problemas com scripts e Docker; recomenda-se renomear para `MECANICAPRO` antes da Fase 1 (decisão do cliente). |
| R-16 | **Ausência de controlo de versões** (a pasta não é um repositório git). | Alto | Certa | Inicializar git no início da Fase 1. |

## 7. Decisões aprovadas (2026-11-18)

Todas as decisões abaixo foram aprovadas pelo cliente (D-01 a D-08 em `10_DEVELOPMENT_PROGRESS.md`). As bibliotecas de §2.1 estão aprovadas; as marcadas "a decidir" (gráficos, E2E, monitorização, EAS) continuam a exigir ADR na fase respectiva.

1. Modelo multi-tenant com `Membership` (ADR-0003, ADR-0005).
2. Chaves primárias UUID (ADR-0004).
3. Bibliotecas de suporte listadas em §2.1.
4. Âmbito fiscal da v1.0 — sem factura certificada (ADR-0011).
5. Armazenamento de tokens na Web (ADR-0007).
6. Renomear a pasta raiz e inicializar git.
