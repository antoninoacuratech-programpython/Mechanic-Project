# 11 — Changelog

Formato inspirado em *Keep a Changelog*. Versões da aplicação seguirão SemVer a partir da Fase 1.

## [Não publicado]

### 2026-11-25 — RF-SOR-10 Peças nas OS com baixa de stock
#### Adicionado
- Linhas de peça de orçamentos e OS podem ligar-se a uma peça do inventário (descrição e preço de venda por omissão); o editor de orçamentos tem "Adicionar peça do stock" com preço e stock disponível.
- OS: secção "Peças do stock" com quantidade aprovada e aplicada; "Aplicar" dá saída do stock da oficina da OS (nunca acima do aprovado — trabalho adicional exige novo orçamento) e "Devolver" repõe ao custo de saída. Endpoints `issue-parts`/`return-parts` (permissão `inventory.issue`); movimentos de OS corrigem-se na OS. Cancelar uma OS com peças aplicadas é recusado (`ORDER_HAS_ISSUED_PARTS`).
- Migration `service_orders.0002` (só acrescenta colunas).
#### Alterado
- Pedidos de escrita esperam até 45 s (leituras 15 s): com a BD remota, uma escrita abandonada pelo cliente era gravada na mesma e o utilizador via um erro falso.

### 2026-11-25 — Fase 4, módulo 4.1 Inventário
#### Adicionado
- Backend `inventory` (ADR-0012): categorias e peças (SKU único por empresa, unidade, preço de venda, mínimo), stock por oficina, movimentos imutáveis (entrada, saída, ajustes, transferência, devolução) com saldo e custo médio ponderado, correcção por movimento inverso, alertas de stock baixo (mínimo da oficina ou da peça), contagens de inventário que geram ajustes ao fechar, ferramentas e equipamentos com estado. Stock negativo recusado salvo configuração da empresa.
- Permissões `inventory.view`, `inventory.manage`, `inventory.adjust`, `inventory.issue`; casos de isolamento para todos os endpoints do inventário.
- Frontend: menu Inventário com separadores Peças, Stock baixo, Movimentos, Contagens e Ferramentas; detalhe da peça (resumo, stock por oficina, mínimo/localização, histórico com correcção); entradas, ajustes e transferências; contagem com quantidades editáveis e diferenças; formatação de quantidades (`formatQty`).
#### Alterado
- Campos de formulário com fundo branco (o Paper usava o fundo menta da página).

### 2026-11-25 — Marca SysMach e design kit (ADR-0018)
#### Alterado
- Produto renomeado de MecânicaPro para SysMach (frontend, e-mails, mensagens do backend, título da API, README e documentação); novos ícones da app e favicon.
- Frontend com os tokens do GUIA-DE-ESTILO: marinho/grafite/laranja, fundo menta, Poppins, Font Awesome 6, raios e sombras do kit, moeda `185.400 Kz`.
- Sidebar grafite de 280 px (recolhida a 80 px entre 1024 e 1199 px) com utilizador, grupos de menu e cartão do plano; topbar de 88 px com breadcrumb.
- Ecrã de entrada segundo o protótipo 01: gradiente, cartão branco com avatar da marca, campos de 64 px com ícone, botão ENTRAR.
- Listas de ordens de serviço, orçamentos e clientes em tabela (`DataTable`) dentro de `SectionCard`, com matrícula (`Plate`) e badges fixos por estado.
- Campos de formulário com foco laranja.
#### Removido
- `login-oficina.jpg`, `logo-mecanicapro.webp` e `BrandTitle` (marca anterior).

### 2026-11-19 — Fase 3, módulo 3.6 Orçamentos e ordens de serviço
#### Adicionado
- Numeração de documentos sem saltos por oficina e ano (`DocumentSequence`, ADR-0009): OS `TAL-2026-000001`, orçamentos `ORC-TAL-2026-000001`.
- Valores monetários (`core.money`, ADR-0008): Decimal, arredondamento meio-para-cima por linha e depois soma; IVA da empresa gravado em cada linha.
- Catálogo de serviços por empresa (categorias, código, preço, horas estimadas).
- Orçamentos: a partir de diagnóstico, de OS ou avulsos; linhas de mão-de-obra/peças/outros com desconto; revisões; envio; decisão do cliente com canal e nome (RF-SOR-04); expiração; imutável depois de aprovado.
- Ordens de serviço: abertura (com diagnóstico, a partir de orçamento aprovado ou directa com quilometragem), estados de 02 §5.1 com permissões por destino, histórico de estados, conclusão com quilometragem de saída, entrega, cancelamento com motivo, reabertura pela gestão; linhas congeladas na aprovação (RF-SOR-13); trabalho adicional exige nova aprovação (RF-SOR-11); limite mensal de OS do plano.
- Tarefas: atribuição a mecânicos, iniciar/pausar/concluir com tempo acumulado, uma tarefa em curso por mecânico; o Mecânico só trabalha nas suas.
- Frontend: Ordens de serviço (lista, abertura, detalhe com acções por estado, tarefas, orçamentos, histórico), Orçamentos (lista, editor de linhas com catálogo, decisão, abrir OS), catálogo; diagnóstico concluído com "Gerar orçamento" e "Abrir OS".
#### Corrigido
- Remover uma fotografia em uso (ex.: a ser descarregada) dava 500 no Windows: o registo é removido e o ficheiro órfão fica registado no log.

### 2026-11-19 — Fase 3, módulo 3.5 Diagnósticos
#### Adicionado
- App `files` (ADR-0010): ficheiros por empresa com tipo verificado pelo conteúdo, máx. 10 MB, nomes UUID, fora da raiz web, servidos só por view autenticada; contam para o armazenamento do plano.
- Backend `diagnostics`: recepção técnica (quilometragem de entrada no histórico do veículo, reclamação, sintomas), checklist configurável (Bom/Atenção/Urgente/N.A.) com a "Inspecção geral" de 15 itens por empresa, problemas com gravidade e recomendações futuras, diagnóstico técnico, fotografias (até 20), concluir/reabrir; auditoria.
- Abrir diagnóstico a partir de um agendamento (RF-APP-05): dados preenchidos e agendamento em atendimento; um diagnóstico por agendamento.
- Permissões `diagnostics.view` (excepto Financeiro; o Mecânico só os seus), `diagnostics.manage` (atendimento, Chefe de oficina, Mecânico em seu nome), `diagnostics.reopen` e `inspection_templates.manage` (gestão + Chefe).
- Frontend: lista de diagnósticos, recepção técnica (nova ou a partir da Agenda), ecrã de detalhe com checklist por grupos, problemas, diagnóstico, recomendações e fotografias (envio na Web; câmara no telemóvel na Fase 6). Cliente HTTP com multipart e transferência autenticada de imagens.
- Testes: 14 de diagnósticos; isolamento para diagnósticos, fotografias e checklists; 2 do cliente HTTP.
#### Corrigido
- Testes: os pedidos dos testes passam a ser JSON por omissão (`TEST_REQUEST_DEFAULT_FORMAT`), como a API; um teste de especialidades falhava com 415.
- Detalhe do diagnóstico com prefetch duplicado (500 ao abrir) — detectado na verificação no browser.

### 2026-11-19 — Ecrã de entrada redesenhado (fotografia da marca)
#### Alterado
- Painel esquerdo com a fotografia oficial da oficina (`frontend/assets/login-oficina.jpg`, 1600 px, 325 KB, convertida da imagem da marca) e mensagem curta sobre gradiente; formulário directo em fundo branco (sem cartão), logótipo no topo, botão azul-escuro, "Esqueceu-se?" na linha do rótulo, rodapé simples. Removidos os ícones decorativos e textos genéricos.
- `FormTextField` aceita `labelAction` (conteúdo à direita do rótulo).
#### Corrigido
- `ImageBackground` no React Native Web sem tamanho explícito transbordava com a largura original da imagem e tapava o formulário.

### 2026-11-19 — Ecrã de entrada com o logótipo oficial
#### Alterado
- Painel esquerdo claro com o logótipo oficial (`frontend/assets/logo-mecanicapro.webp`), três pontos de confiança e rodapé; no telemóvel o logótipo fica no topo.
- Cartão branco com título "Bem-vindo de volta", campos com ícones, mostrar/ocultar palavra-passe, "Esqueceu a palavra-passe?" junto ao campo, avisos e erros em caixas coloridas, nota de ligação segura. Aplica-se também aos ecrãs de recuperação de palavra-passe e convite (mesmo layout).

### 2026-11-19 — Fase 3, módulo 3.4 Agendamentos
#### Adicionado
- Backend `appointments`: agendamento com oficina, cliente, veículo (tem de ser do cliente), serviço, início/fim, responsável e observações; estados Agendado → Confirmado → Em atendimento → Concluído, e Cancelado (motivo obrigatório) / Não compareceu (só após a hora marcada); edição só antes do atendimento; auditoria das alterações e mudanças de estado.
- Avisos de agenda do responsável (RF-APP-04): sobreposição com outro agendamento activo, ausência e fora do horário semanal — confirmáveis com `confirm_conflicts`.
- Calendário: intervalo `start_from`/`start_to` (máx. 62 dias), filtros por oficina, responsável e estado.
- Permissões `appointments.view` (todos excepto Financeiro; o Mecânico só vê os seus), `appointments.manage` (atendimento + Chefe de oficina), `appointments.cancel` (atendimento).
- `mechanics.selectors.availability_issues()` devolve os motivos de indisponibilidade (usado pelos agendamentos).
- Frontend: ecrã Agenda com vistas dia/semana/mês, navegação, filtros por oficina e responsável, acções de estado e cancelamento com motivo; formulário com selector de cliente, veículos do cliente, duração e avisos de conflito. Utilitários de datas em `utils/calendar.ts` com 6 testes.
- Testes backend: 18 de agendamentos; caso de isolamento para agendamentos.

### 2026-11-19 — Fase 3, módulo 3.3 Mecânicos
#### Adicionado
- Backend `mechanics`: perfil do mecânico por oficina, ligação opcional a um utilizador (Mecânico ou Chefe de oficina), n.º de funcionário único, custo/hora interno; especialidades com nível (10 habituais criadas por empresa); horário semanal com vários períodos por dia; ausências sem sobreposição; `selectors.is_available()` para os agendamentos (3.4). Auditoria em todas as alterações.
- Permissões `mechanics.view` (equipa), `mechanics.manage` e `mechanics.absences` (gestão + Chefe de oficina), `mechanics.deactivate` (gestão), `mechanics.cost` (gestão + Financeiro), `specialties.manage` (gestão). Dados limitados às oficinas acessíveis da membership.
- Frontend: ecrã Mecânicos (pesquisa, filtro por especialidade, registo/edição com especialidades e nível, ligação de conta, disponibilidade com horário e ausências, gestão de especialidades).
- Testes: 20 de mecânicos; isolamento para mecânicos, ausências e especialidades.
#### Corrigido
- Segurança: `POST /vehicles/{id}/transfer/` sobre um veículo de outra empresa respondia 400 (validação do corpo) em vez de 404, revelando que o veículo existia — detectado pela suite de isolamento. A correcção é estrutural: `TenantScopedViewSet` resolve o objecto antes de qualquer handler; novo teste de isolamento com corpo inválido para todos os endpoints.
- Sessão: uma falha de rede ou do servidor ao renovar a sessão já não termina a sessão. No arranque repete com espera crescente (~30 s); a meio da sessão o pedido falha com "sem ligação" e a sessão mantém-se.

### 2026-11-19 — Fase 3, módulos 3.1 Clientes e 3.2 Veículos
#### Adicionado
- Backend `customers`: clientes particulares/empresas, contactos adicionais, pesquisa por nome, telefone (normalizado E.164), NIF, e-mail ou matrícula; NIF único por empresa (`CUSTOMER_NIF_EXISTS`); aviso de telefone repetido com confirmação explícita (`POSSIBLE_DUPLICATE_CUSTOMER` + `confirm_duplicate`); desactivar/reactivar; auditoria.
- Backend `vehicles`: matrícula e VIN únicos por empresa, histórico de proprietários (transferência), leituras de quilometragem (redução exige motivo — `MILEAGE_DECREASE_REQUIRES_REASON`), desactivar/reactivar; auditoria.
- Permissões `customers.*` e `vehicles.*` na matriz RBAC; casos de isolamento entre empresas para clientes, contactos e veículos.
- Frontend: ecrãs Clientes (pesquisa, filtro, ficha com contactos e veículos) e Veículos (registo com selector de cliente, edição, transferência, quilometragem, desactivação); itens de menu condicionados por `customers.view` / `vehicles.view`.
- Comando `seed_demo` (apenas `DEBUG`): empresa de demonstração com equipa, clientes e veículos fictícios; credenciais aleatórias em `backend/.demo_credentials.json` (não versionado).
#### Corrigido (durante a verificação no browser)
- Telefones fixos angolanos (`2XX XXX XXX`) eram gravados sem o indicativo +244 (ex.: `+222…`, indicativo da Mauritânia). Números nacionais de 9 dígitos começados por 2 ou 9 passam a levar +244. Clientes já gravados com fixos não são corrigidos automaticamente (apenas dados de demonstração afectados).
- Diálogos com consultas próprias (ficha do cliente) falhavam com "No QueryClient set": os portais do Paper eram desenhados fora dos fornecedores. Há agora um `Portal.Host` dentro de sessão, consultas e mensagens.
- O aviso de telefone repetido ficava escondido no fundo do formulário; passa a aparecer junto aos botões.
- Pesquisas de clientes e veículos só consultam a API 300 ms depois de parar de escrever (`hooks/useDebounced`).

### 2026-11-19 — Correcção do formulário de login (preenchimento automático)
#### Corrigido
- Com credenciais preenchidas pelo browser, o rótulo do campo ficava por cima do valor e o login enviava campos vazios (o Chrome não dispara eventos que o React Native Web receba). Os rótulos dos formulários passam a ficar fixos acima dos campos e o login lê o valor real dos campos no momento do envio (`utils/autofill.ts`).
- O campo de e-mail mostra um exemplo (`nome@empresa.ao`): o login é por e-mail, não por nome de utilizador.

### 2026-11-19 — Testes com PostgreSQL local (ADR-0017)
#### Adicionado
- `TEST_DATABASE_URL` opcional: os testes usam um PostgreSQL local em vez do servidor de desenvolvimento (Neon).
- `backend/scripts/check_test_db.py`: mostra o servidor dos testes (sem palavras-passe) e verifica a ligação e a permissão para criar a base de testes.
- Instruções de instalação no README.

### 2026-11-19 — Fase 2, Tarefa 2.6 (frontend funcional)
#### Adicionado
- Sessão no cliente (`AuthContext`): restauro silencioso no arranque, login, escolha de empresa, logout; access token só em memória; refresh em cookie HttpOnly (Web) ou `expo-secure-store` (mobile).
- Cliente HTTP com renovação automática em 401 (uma única renovação partilhada por pedidos simultâneos) e fim de sessão quando irrecuperável.
- Ecrãs: login, recuperar/redefinir palavra-passe, aceitar convite, escolher empresa; Início (dados reais: plano, utilização, estado do sistema), Oficinas, Equipa e convites, Empresa e assinatura, A minha conta; consola da plataforma (Empresas, Planos).
- Layout responsivo (barra lateral ≥ 1024 px; menu deslizante em ecrãs estreitos); menu filtrado pelas permissões da sessão.
- Dependências: `expo-secure-store`, `react-hook-form`, `zod`, `@hookform/resolvers`.
- 24 testes frontend novos (renovação de sessão, encaminhamento, formatação Kz, validação).
- Backend: `POST /api/v1/platform/tenants/{id}/invite-owner/` (primeiro Proprietário) e `dev_invite_link` nas respostas de convite apenas com `DEBUG`.
#### Corrigido (durante a verificação no browser)
- Recarregar uma página protegida (ex.: `/team`) enviava para o Início: os layouts já não redireccionam enquanto a sessão é restaurada.
- Mensagens (snackbar) ficavam vazias durante a animação de saída.
- Desmarcar "Sede" ao editar a sede deixaria a empresa sem sede: a opção fica bloqueada para a sede actual.

### 2026-11-18 — Fase 2, Tarefas 2.3–2.5
#### Adicionado
- 2.3: `TenantScopedViewSet`, `RolePermission` e registo RBAC (`accounts`); `TenantScopedRelatedField` (`core`); app `workshops` (Workshop, WorkshopAccess, endpoints); suite automática de isolamento que falha se um endpoint de empresa não tiver caso de teste; permissões efectivas em `/auth/me/`.
- 2.4: app `subscriptions` (Plan, Subscription, limites por contadores registados — ADR-0016); consola `/api/v1/platform/`; `/api/v1/tenant/` e `/api/v1/tenant/subscription/`; `core.permissions.IsPlatformAdmin`.
- 2.5: `core.AuditLog` (só inserção) e auditoria das operações críticas; bloqueio de login (5 falhas/15 min); recuperação e alteração de palavra-passe; convites com token em hash; gestão da equipa com hierarquia de perfis e protecção do último Proprietário; `PUT /users/{id}/workshops/`; limites de pedidos (throttling) nos endpoints públicos sensíveis.
#### Corrigido
- `DELETE` em endpoints sem eliminação devolvia erro de configuração em vez de 405.
- Avisos no schema OpenAPI (queryset sem empresa na geração, autenticação não documentada, colisões de enumerações): schema passa com `--fail-on-warn`.

### 2026-11-18 — Fase 2, Tarefa 2.2 (autenticação JWT)
#### Adicionado
- Dependência `djangorestframework-simplejwt` (aprovada em D-04) e app `token_blacklist`.
- Endpoints `POST /api/v1/auth/login/`, `/refresh/`, `/select-tenant/`, `/logout/` e `GET /api/v1/auth/me/`.
- `TenantJWTAuthentication`: valida `token_version`, relê a membership e o estado da empresa em cada pedido; expõe `request.membership` e `request.tenant`.
- Rotação do refresh com detecção de reutilização (bloqueio de linha); refresh em cookie HttpOnly/SameSite=Strict na Web com verificação `X-Requested-With`; refresh no corpo para mobile (30 dias).
- Service `revoke_all_sessions` (invalida todos os tokens do utilizador).
- 29 testes de API de autenticação.
#### Alterado
- Formato de erros: códigos específicos de excepções com detalhe em dicionário (SimpleJWT) e mensagens fixas em português para `TOKEN_NOT_VALID`.
#### Corrigido (durante a tarefa)
- Importação circular entre a classe de autenticação e `rest_framework.views`.
- Views públicas de sessão respondiam 403 em vez de 401 em sessões inválidas.
- `SELECT … FOR UPDATE` sobre o token falhava no PostgreSQL por causa de um join opcional.

### 2026-11-18 — Fase 2, Tarefa 2.1 (modelos base, empresas, contas)
#### Adicionado
- `core.models`: `UUIDModel`, `TimeStampedModel`, `BaseModel` (abstractos).
- App `tenants`: `Tenant` (estados EM_TESTE/ACTIVA/SUSPENSA/CANCELADA), `TenantSettings` (moeda, fuso, IVA configurável, stock negativo, validade de orçamentos), `TenantOwnedModel`; service `create_tenant` com normalização de NIF e slug único.
- App `accounts`: `User` próprio (login por e-mail sem distinção de maiúsculas, UUID, `is_platform_admin`, `token_version`), `Role` (8 perfis), `Membership` com constraints da regra ADR-0005; services `create_user` e `add_membership`; admin Django.
- 28 testes novos (modelos, services e constraints da BD).
#### Alterado
- `AUTH_USER_MODEL = "accounts.User"`.
- BD de desenvolvimento (Neon) reposta com autorização do cliente (sem dados) e migrations aplicadas.

### 2026-11-18 — Fase 1 (modo local sem Docker)
#### Adicionado
- ADR-0015: desenvolvimento local sem Docker com PostgreSQL Neon e Redis opcional.
- Estado de componente `not_configured` em `/api/health/ready/` (Redis ausente em dev não causa 503); apresentado como "Não configurado" no ecrã de estado.
- Instruções "Alternativa sem Docker" no README.
#### Alterado
- `REDIS_URL` passa a opcional em `base.py` (cache em memória e Celery síncrono quando vazio); `prod.py` recusa arrancar sem Redis.

### 2026-11-18 — Fase 1 (fundação)
#### Adicionado
- `backend/`: Django 5.2 LTS + DRF + drf-spectacular; settings `dev`/`test`/`prod` por variáveis de ambiente; Celery (worker e beat); Argon2; CORS.
- `apps.core`: endpoints `GET /api/health/live/` e `/api/health/ready/`; formato único de erros da API (`api_exception_handler`, `DomainError`, 404/500 JSON em `/api/`); `X-Request-ID` em todas as respostas e nos logs.
- Testes backend (pytest): saúde, formato de erros, request id, validação do schema OpenAPI.
- `backend/Dockerfile` (alvos `dev` e `prod`, utilizador não-root), `docker-compose.yml` (PostgreSQL 16, Redis 7, backend, worker, beat), `.env.example` (raiz e backend), `.gitattributes` (LF em scripts).
- `frontend/`: Expo SDK 58, TypeScript, Expo Router (`app/`), React Native Web, React Native Paper, TanStack Query; cliente HTTP central com tempo limite e conversão de erros; tema com tokens; estados de carregamento e erro; ecrã técnico de estado do sistema ligado à API real.
- Testes frontend (Jest): cliente HTTP, contraste WCAG do tema, componente de estado do sistema.

#### Corrigido
- Cor `orange.700` alterada de `#C25A0E` (4,4:1, falhava AA) para `#B4530A` (≈ 5,0:1).
- Ligação à BD sem tempo limite podia bloquear o arranque e a verificação de saúde indefinidamente: adicionado `DATABASE_CONNECT_TIMEOUT`.

#### Removido
- Ficheiros do modelo `create-expo-app` que não pertencem ao produto: `LICENSE` (MIT da Expo), `AGENTS.md`, `App.tsx`, `index.ts`, `.claude/settings.json`.

### 2026-11-18 — Fase 0 (aprovação)
#### Alterado
- Decisões D-01 a D-08 aprovadas pelo cliente; ADRs 0001–0014 passam de "Proposto" a "Aceite" (ADR-0011 com validação jurídica pendente).
- `07_UI_UX_GUIDELINES.md`: regra de texto escuro nos botões laranja passa a obrigatória.
- `03_TECHNICAL_ARCHITECTURE.md` §7 e `10_DEVELOPMENT_PROGRESS.md` reflectem as aprovações.
#### Adicionado
- Repositório git inicializado na pasta do projecto.

### 2026-11-18 — Fase 0
#### Adicionado
- `README.md` com a visão do projecto, a estrutura do repositório e as regras de trabalho.
- Documentação `docs/00` a `docs/11`: visão geral, requisitos, arquitectura funcional e técnica, base de dados, API, segurança, UI/UX, testes, implantação, progresso e changelog.
- ADRs 0001–0014 em `docs/ADR/` e o respectivo índice.
