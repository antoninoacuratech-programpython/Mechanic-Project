# 10 — Progresso do Desenvolvimento

> Fonte de verdade do estado do projecto. Actualizar no fim de cada tarefa/sessão.

**Fase actual:** FASE 2 — Multi-tenancy e Autenticação (Tarefas 2.1–2.6 implementadas)
**Estado:** Backend e frontend da Fase 2 implementados e verificados ponta-a-ponta no browser contra a API real. **A Fase 2 não está fechada:** a suite completa do backend ainda não teve uma execução limpa, porque a ligação à internet deste PC cai repetidamente (DNS e porta 5432 recusada) e os testes usam o Neon. Ver "Fase 2 — pendências".
**Última actualização:** 2026-12-04

## Processo da oficina e perfis (ADR-0019, em curso desde 2026-12-04)

Pedido do cliente: seguir a especificação do processo da oficina (recepção → diagnóstico → orçamento → aprovação → OS → execução → stock → controlo de qualidade → facturação → entrega), com a matriz de permissões e as restrições no backend.

| Etapa | Estado |
|---|---|
| 1. Sete perfis e matriz de permissões | Implementado: Administrador, Gerente, Recepcionista, Chefe de oficina, Mecânico, Armazém, Caixa (`accounts.0002`, só altera as opções). Matriz em `permissions_registry.py`; menu montado a partir das permissões; o Gerente não gere Administradores/Gerentes (`ROLE_NOT_ALLOWED`); concluir o QC passa a exigir `service_orders.quality` (Chefe/Direcção); saída de peças por OS só Armazém/Direcção |
| 2. Recepção (ficha imprimível, fotografias, validação) | Implementado: na OS, reclamação do cliente, nível de combustível, estado do veículo, objectos deixados e até 20 fotografias; "Validar recepção" (exige a reclamação) bloqueia esses dados e as fotografias (`RECEPTION_VALIDATED`); a ficha de recepção imprimível (`/ficha/<id>`) tem dados da oficina, cliente, veículo, fotografias e assinaturas. Migration `service_orders.0003` (só acrescenta). Fluxo verificado na API em execução |
| 3. Orçamento (limite de desconto e aprovação, comprovativo, autorização excepcional, orçamento adicional) | Implementado: limite de desconto por utilizador (% do valor bruto; definido na Equipa, só para a Recepção; a Direcção não tem limite). Acima do limite o envio é recusado (`DISCOUNT_APPROVAL_REQUIRED`) até o Gerente aprovar o pedido; quem pede não decide (`SELF_APPROVAL_NOT_ALLOWED`); aumentar o desconto depois de aprovado exige nova aprovação. Filtro "Descontos a aprovar" nos orçamentos. A decisão do cliente exige o nome de quem decidiu; comprovativo (fotografia ou PDF) junta-se depois da decisão e não se substitui. "Autorização excepcional" (Direcção, com motivo) passa a OS a Aprovada sem orçamento aprovado, com registo no histórico e na auditoria. O orçamento adicional já existia (trabalho adicional na OS exige nova aprovação). Corrigido o filtro `status` com vírgulas na lista de orçamentos ("Por decidir" vinha vazio). Migrations `accounts.0003` e `service_orders.0004` (só acrescentam). Fluxo verificado na API em execução |
| 4. Pedidos e reservas de peças | Implementado: o Mecânico pede peças de uma linha aprovada da OS (nunca mais do que o aprovado por aplicar: trabalho extra exige orçamento); o Chefe valida ou rejeita (com motivo; o pedido do Chefe/Direcção nasce validado); o Armazém reserva o stock livre ou, sem stock, o pedido fica "Sem stock (aguarda compra)" e pode ser reverificado; a entrega dá saída de stock na linha da OS. Stock reservado não pode ser consumido por outra OS (`STOCK_RESERVED`); cancelar a OS cancela os pedidos em aberto. Ecrã "Pedidos de peças" (Armazém, Chefe, Mecânico) e secção na OS. Migration `service_orders.0005` (só cria a tabela). Fluxo verificado na API em execução com os perfis de demonstração |
| 5. Compras e fornecedores | Implementado: nova app `purchasing`. Fornecedores (NIF único quando preenchido, activar/desactivar). Pedido de compra `PC-<ANO>-<NNNNNN>`: o Armazém prepara o rascunho (peças, quantidades, custo estimado; por omissão o custo médio) e submete; a Direcção aprova ou rejeita (com motivo); quem criou ou submeteu não aprova (`SELF_APPROVAL_NOT_ALLOWED`). Recepção total ou parcial com guia/factura do fornecedor: entrada em stock com custo médio ponderado e movimento ligado à recepção. Os pedidos de peças "Sem stock" têm botão "Comprar" (ficam ligados à linha da compra) e são reservados automaticamente quando a mercadoria chega; compra rejeitada ou cancelada liberta-os. Ecrãs Compras (lista e detalhe) e Fornecedores no menu Armazém. Migrations `purchasing.0001` e `service_orders.0006` (só acrescentam). Fluxo verificado na API em execução |
| 6. Controlo de qualidade (checklist, segregação) | Implementado: a OS só sai do controlo de qualidade por uma inspecção registada (`POST /service-orders/{id}/quality-check/`): checklist de 8 pontos definida no backend (todos respondidos, conforme/não conforme com nota), teste de estrada e observações. Aprovar exige todos conformes e a km de saída (OS concluída); reprovar devolve à execução com os pontos falhados no histórico. Quem tem tarefas na OS não a inspecciona (`SELF_INSPECTION_NOT_ALLOWED`); só Chefe e Direcção inspeccionam. Todas as inspecções ficam no detalhe da OS. A entrega continua a exigir a OS concluída, logo QC aprovado. Migration `service_orders.0007` (nova tabela). Fluxo verificado na API em execução |
| 7. Facturação e caixa (pagamentos parciais, dívidas, recibos, estorno; entrega condicionada) | Implementado: nova app `billing`. Documento de cobrança interno e não fiscal `DC-<ANO>-<NNNNNN>`, emitido pela Caixa/Direcção a partir de uma OS concluída, com retrato do emitente, cliente, veículo e linhas; campo para o n.º da factura emitida no software certificado. Pagamentos parciais (numerário, Multicaixa, transferência, outro), cada um com recibo `RC-<ANO>-<NNNNNN>`; nunca acima do saldo. Estorno (Direcção, com motivo) marca o recibo e reabre o saldo; anulação (Direcção, com motivo) só sem pagamentos válidos; o documento seguinte da mesma OS substitui o anulado (rectificação). Nada se apaga. A entrega do veículo exige o documento pago (`DELIVERY_NOT_INVOICED`, `DELIVERY_NOT_PAID`), salvo entrega a crédito autorizada pela Direcção; OS sem valor entregam-se sem documento. Reabrir uma OS cobrada exige anular o documento (`ORDER_INVOICED`). Ecrã Caixa (por facturar, por cobrar, dívidas por cliente, caixa do dia por meio de pagamento, todos), secção Cobrança na OS, documento e recibo imprimíveis (`/documento/<id>`, `/recibo/<id>`), estado do pagamento em Entregar veículo. Migration `billing.0001` (novas tabelas). Fluxo verificado na API em execução |
| 8. Relatórios por perfil, RH, ecrã de auditoria | Implementado: novas apps `reports` e `hr`. Relatórios num período (este mês, mês anterior, 30 dias, este ano; até um ano): Serviços (Direcção, Recepção, Chefe: OS abertas/concluídas/entregues/canceladas, dias até concluir, orçamentos e taxa de aprovação, controlo de qualidade, OS em curso por estado), Financeiro (Direcção, Caixa: facturado, recebido por meio líquido de estornos, dívidas e vencidas, documentos sem n.º fiscal, anulados), Produtividade (Direcção, Chefe; o Mecânico só vê a sua linha: tarefas, horas, OS entregues, mão-de-obra repartida, QC reprovado), Armazém (Direcção, Armazém: valor do stock, abaixo do mínimo, consumo nas OS, compras recebidas, perdas em ajustes). RH (Direcção): salário base e comissão por colaborador (utilizadores e mecânicos sem acesso), cada alteração é um registo novo com data de início (histórico, sem edição); só o Administrador define a remuneração da Direcção (`ROLE_NOT_ALLOWED`); folha do mês com a comissão sobre a mão-de-obra sem IVA das OS entregues, repartida pelo tempo trabalhado. Auditoria (Direcção): consulta só de leitura com filtro por grupo de acções, pesquisa e detalhe das alterações. Menu Gestão. Migration `hr.0001` (nova tabela). Fluxo verificado na API em execução com os sete perfis |

**Testes rápidos sem internet:** `TEST_DATABASE_URL=sqlite:///test_local.sqlite3 .venv/Scripts/python.exe -m pytest` corre a suite completa em SQLite local (~30 s; 438 testes a 2026-12-06). A referência continua a ser o PostgreSQL.

## Fase 4 — Inventário e Financeiro (em curso)

| Módulo | Estado |
|---|---|
| 4.1 Inventário | Implementado (backend: peças, categorias, stock por oficina, movimentos imutáveis com custo médio ponderado, ajustes, transferências, correcções por movimento inverso, alertas de stock baixo, contagens, ferramentas; ecrãs: lista de peças, stock baixo, movimentos, contagens, ferramentas, detalhe da peça, contagem). Entrada e correcção verificadas no browser. Testes escritos; **execução limpa pendente** (cortes de ligação ao Neon) |
| RF-SOR-10 Peças em orçamentos/OS (saída e devolução de stock) | Implementado: linhas de peça ligadas ao inventário (orçamento → OS), "Aplicar" retira do stock da oficina da OS até à quantidade aprovada, "Devolver" repõe ao custo de saída, OS com peças aplicadas não se cancela. Migration `service_orders.0002` aplicada no Neon; fluxo verificado no browser. **Decisão:** baixa quando a peça é aplicada, sem reserva prévia (a reserva de RF-SOR-10 fica para quando houver compras/encomendas, 4.2) |
| 4.2 Fornecedores e compras | Por fazer |
| 4.3 Financeiro | Por fazer |

## Fase 3 — Operação base (concluída, com a pendência de testes da Fase 2)

Modo contínuo aprovado pelo cliente: um módulo de cada vez, com backend, permissões, isolamento, testes, ecrãs e verificação.

| Módulo | Estado |
|---|---|
| 3.1 Clientes | Implementado (backend + ecrãs); migrations aplicadas no Neon |
| 3.2 Veículos | Implementado (backend + ecrãs); migrations aplicadas no Neon |
| 3.3 Mecânicos | Implementado (backend + ecrã); migrations aplicadas no Neon. Tarefas e histórico de trabalhos chegam com as OS (3.6) |
| 3.4 Agendamentos | Implementado (backend + agenda dia/semana/mês); migration aplicada no Neon. Conversão em diagnóstico/OS chega com 3.5/3.6 |
| 3.5 Diagnósticos | Implementado (backend + lista + ecrã de detalhe + ligação à Agenda); migrations aplicadas no Neon. Câmara no telemóvel na Fase 6; orçamento a partir do diagnóstico na 3.6 |
| 3.6 Orçamentos / OS | Implementado (backend + ecrãs de orçamentos, OS, tarefas, catálogo); migrations aplicadas no Neon; fluxo completo verificado no browser. Peças/stock e conta a receber na Fase 4; PDF na Fase 5 |

- Dados de demonstração: `python manage.py seed_demo` (só com `DEBUG`). Credenciais em `backend/.demo_credentials.json`.
- Os testes com BD continuam sujeitos à latência/instabilidade da ligação ao Neon (ver ADR-0017).

## Fase 2 — Multi-tenancy e Autenticação

| Tarefa | Conteúdo | Estado |
|---|---|---|
| 2.1 | Modelos base (`core`), `tenants` (Tenant, TenantSettings, TenantOwnedModel), `accounts` (User, Membership) | **Concluída** — 28 testes novos; 48 no total a passar |
| 2.2 | Autenticação JWT: login, refresh com rotação/blacklist, logout, `me`, escolha de empresa; cookie HttpOnly na Web (ADR-0007) | Implementada; 29 testes de API; verificada no browser |
| 2.3 | Contexto de tenant, `TenantScopedViewSet`, `TenantScopedRelatedField`, `workshops` (Workshop, acesso por oficina), suite automática de isolamento | Implementada; suite de isolamento cobre `workshop`, `member`, `invitation` |
| 2.4 | `subscriptions` (Plan, Subscription, limites) e consola da plataforma | Implementada (ADR-0016); verificada no browser |
| 2.5 | Convites, recuperação de palavra-passe, bloqueio por tentativas, `AuditLog` | Implementada; + convite do primeiro Proprietário pela plataforma |
| 2.6 | Frontend: login, armazenamento seguro, rotas protegidas, escolha de empresa | Implementada e alargada: todos os ecrãs do backend existente (oficinas, equipa, convites, empresa, conta, consola da plataforma); 49 testes frontend |

### Fase 2 — pendências (bloqueiam o fecho da fase)
1. **Execução limpa da suite completa do backend.** Três execuções foram invalidadas por cortes de internet (falhas de DNS `getaddrinfo`, `Permission denied 10013` na porta 5432, ligação fechada a meio). Em todas, os testes que conseguiram correr passaram; nenhuma falha foi atribuída a código. Preparado (ADR-0017): definir `TEST_DATABASE_URL` com um PostgreSQL local e verificar com `scripts/check_test_db.py`. **Aguarda o cliente instalar o PostgreSQL para Windows** (instruções no README, secção "Testes com PostgreSQL local").
2. ~~Limpar os dados de verificação no Neon~~ — feito em 2026-11-19 (a BD de desenvolvimento ficou sem empresas, utilizadores nem planos).
3. Verificação no browser feita (Web, ecrã largo e 375 px): login do Super Admin, criação de plano, adesão de empresa, convite de Proprietário (link de desenvolvimento), aceitação do convite com criação de conta, Início com dados reais, criação de oficina (código normalizado, primeira = sede), menu móvel, recarregamento de página com sessão restaurada pelo cookie HttpOnly. Não verificado: app nativa Android/iOS (Expo Go).

### Como usar (desenvolvimento)
1. Criar o Super Administrador: na pasta `backend`, `.venv\Scripts\python manage.py createsuperuser`.
2. Entrar em http://localhost:8081 → Planos → criar plano → Empresas → Registar empresa → menu da empresa → Convidar Proprietário.
3. Com `DEBUG` activo, o link do convite aparece no ecrã (em produção só por e-mail). Abrir o link, criar a conta do Proprietário.

### Reposição da BD de desenvolvimento (Neon) — executada em 2026-11-18
Autorizada pelo cliente. Verificado antes: só existiam as 10 tabelas base do Django, sem utilizadores nem sessões (apenas metadados: 24 permissões, 6 tipos de conteúdo, 18 registos de migrations). Executado `DROP SCHEMA public CASCADE; CREATE SCHEMA public;` e `migrate`. Resultado: 13 tabelas; constraints confirmadas na BD (`lower(email)` único, `UNIQUE(tenant, user)`, índice parcial de membership de equipa activa, `CHECK` do IVA). API `ready` = 200 e admin acessível.

Para criar o Super Administrador da plataforma (o cliente define a palavra-passe), na pasta `backend`: `.venv\Scripts\python manage.py createsuperuser`.

### Observação — desempenho dos testes
Com o Neon (us-east-2), a suite demora ~4 min (48 testes), sobretudo pela latência de rede em cada consulta. Com PostgreSQL local (Docker ou nativo) a mesma suite deverá correr em segundos. Não é bloqueante, mas tornar-se-á incómodo à medida que os testes crescem.

## Fase 1 — Fundação do Projecto (concluída; verificação Docker pendente)

| Entregável | Estado | Evidência |
|---|---|---|
| Configuração Django (settings dev/test/prod, `.env`) | Feito | `manage.py check` sem problemas |
| Configuração PostgreSQL | Feito e verificado | Neon (PostgreSQL 18.7): `migrate` OK; suite completa (20 testes) incluindo `test_check_database_ok_against_real_database` |
| Redis + Celery (config, worker, beat) | Feito; Redis opcional em dev (ADR-0015); **não verificado com Redis real** | `config/celery.py`; serviços no compose |
| OpenAPI / Swagger | Feito | Schema validado sem avisos (teste automático) |
| Formato de erros da API + `X-Request-ID` | Feito | 10 testes |
| Endpoints de saúde `live` / `ready` | Feito | Testes + verificação manual ponta-a-ponta |
| Expo + TypeScript + Expo Router + React Native Web | Feito | `tsc` sem erros; `expo export --platform web` OK; `expo-doctor` 20/20 após correcção |
| Tema (tokens, Paper) com contraste AA verificado | Feito | 11 testes de contraste |
| Cliente HTTP central + TanStack Query | Feito | 9 testes |
| Ecrã técnico de estado do sistema | Feito | 3 testes de componente + verificado no browser com API real |
| Docker (Dockerfile dev/prod, docker-compose) | Escrito, **não executado** | YAML validado; Docker não instalado |
| Variáveis de ambiente (`.env.example` raiz, backend, frontend) | Feito | — |

### Fase 1 — pendências
1. Docker: o cliente deve correr `wsl --update --web-download` (PowerShell de administrador) para o Docker Desktop arrancar; depois executar `docker compose up --build` e verificar com Redis real. Não bloqueia a Fase 2 (modo local funcional).
2. Renomear a pasta para `MECANICAPRO` (D-07) — ver nota abaixo.
3. Primeiro commit git — o cliente vai fazê-lo (identidade git ainda não configurada).
4. Regenerar a palavra-passe da BD Neon (foi partilhada em conversa).

### ⚠ Atenção para o início da Fase 2 — modelo de utilizador
A BD Neon já tem as tabelas base do Django (`auth`, `admin`, `sessions`, `contenttypes`) criadas pelo `migrate` da Fase 1, **sem dados**. A Fase 2 introduz um modelo de utilizador próprio (`accounts.User`, `AUTH_USER_MODEL`), e o Django não suporta trocar o modelo de utilizador depois de as tabelas `auth` existirem. Será necessário **repor a BD de desenvolvimento** (apagar as tabelas actuais, vazias) antes da primeira migration da Fase 2. É uma operação destrutiva: será pedida autorização explícita no início da Fase 2.

## Fase 0 — Engenharia e Documentação (concluída)

| Entregável | Documento | Estado |
|---|---|---|
| Levantamento de requisitos | `01_REQUIREMENTS.md` | Entregue para revisão |
| Requisitos funcionais | `01_REQUIREMENTS.md` §2 | Entregue para revisão |
| Requisitos não funcionais | `01_REQUIREMENTS.md` §3 | Entregue para revisão |
| Casos de uso | `01_REQUIREMENTS.md` §4 | Entregue para revisão |
| Critérios de aceitação | `01_REQUIREMENTS.md` §5 | Entregue para revisão |
| Arquitectura funcional | `02_FUNCTIONAL_ARCHITECTURE.md` | Entregue para revisão |
| Arquitectura técnica e riscos | `03_TECHNICAL_ARCHITECTURE.md` | Entregue para revisão |
| Modelo conceptual e diagramas ER | `04_DATABASE_DESIGN.md` | Entregue para revisão |
| Convenções e catálogo da API | `05_API_DOCUMENTATION.md` | Entregue para revisão |
| Segurança | `06_SECURITY.md` | Entregue para revisão |
| UI/UX | `07_UI_UX_GUIDELINES.md` | Entregue para revisão |
| Estratégia de testes | `08_TESTING_STRATEGY.md` | Entregue para revisão |
| Implantação | `09_DEPLOYMENT.md` | Entregue para revisão |
| Estrutura do repositório | `README.md`, ADR-0002 | Entregue para revisão |
| ADRs | `ADR/0001`–`0014` | Aceites (2026-11-18) |

## Decisões do cliente

| # | Decisão | Referência | Estado |
|---|---|---|---|
| D-01 | Modelo multi-tenant com coluna `tenant_id` + filtragem obrigatória na aplicação | ADR-0003 | Aprovada 2026-11-18 |
| D-02 | Chaves primárias UUID | ADR-0004 | Aprovada 2026-11-18 |
| D-03 | Modelo `Membership` (staff numa empresa; cliente em várias) | ADR-0005 | Aprovada 2026-11-18 |
| D-04 | Bibliotecas de suporte | `03_TECHNICAL_ARCHITECTURE.md` §2.1 | Aprovada 2026-11-18 |
| D-05 | Armazenamento de tokens na Web (cookie HttpOnly) | ADR-0007 | Aprovada 2026-11-18 |
| D-06 | Âmbito fiscal da v1 (sem factura certificada AGT) | ADR-0011 | Aprovada 2026-11-18 (validação jurídica pendente) |
| D-07 | Renomear a pasta raiz para `MECANICAPRO` e inicializar git | ADR-0002, R-15, R-16 | Aprovada 2026-11-18 — git inicializado; **renomeação a fazer pelo cliente** (ver nota) |
| D-08 | Texto escuro nos botões laranja (contraste) | `07_UI_UX_GUIDELINES.md` §2 | Aprovada 2026-11-18; substituída em parte pela ADR-0018 (2026-11-25) |

Nota D-07: a pasta é o directório de trabalho da sessão activa do assistente; renomeá-la durante a sessão quebraria a sessão. O cliente deve fechar a sessão, renomear `GESTAO DE MECANICAS` → `MECANICAPRO` e abrir uma nova sessão na pasta renomeada. O histórico git acompanha a pasta.

Decisões que podem esperar pela fase respectiva: biblioteca de gráficos (Fase 5), ferramenta E2E (Fase 7), alojamento e monitorização (Fase 7), EAS (Fase 6), fornecedor de SMS/WhatsApp.

## Fases seguintes

| Fase | Estado |
|---|---|
| 1 — Fundação do Projecto | Implementada; verificação com Docker pendente |
| 2 — Multi-tenancy e Autenticação | Em curso (2.1 concluída) |
| 3 — Operação da Oficina | Não iniciada |
| 4 — Inventário e Financeiro | Em curso (4.1 implementado) |
| 5 — Dashboard e Relatórios | Não iniciada |
| 6 — Mobile e Portal do Cliente | Não iniciada |
| 7 — Testes e Produção | Não iniciada |

## Código
- `backend/`: projecto Django `config` + app `core` (saúde, erros, request id). Nenhuma app de domínio ainda (entram a partir da Fase 2).
- `frontend/`: Expo SDK 58 com rotas em `app/` e código em `src/` (`components`, `constants`, `features/system`, `services`, `theme`, `types`). As restantes subpastas da especificação (`hooks`, `contexts`, `navigation`, `utils`) serão criadas quando tiverem conteúdo.
- `infrastructure/`: ainda não existe (produção, Fase 7).

## Registo de sessões

| Data | Sessão | Resultado |
|---|---|---|
| 2026-11-18 | Fase 0 — documentação inicial | Criados os documentos 00–11, o README e os ADRs 0001–0014 |
| 2026-11-18 | Fase 0 — aprovação | Decisões D-01 a D-08 aprovadas; ADRs 0001–0014 passam a "Aceite"; repositório git inicializado |
| 2026-11-18 | Fase 1 — fundação | Backend e frontend criados; 17 testes backend e 25 frontend a passar; verificação com Docker pendente |
| 2026-11-18 | Fase 2 — Tarefa 2.1 | Apps `tenants` e `accounts`; `AUTH_USER_MODEL`; 48 testes a passar |
| 2026-11-19 | Fase 2 — Tarefas 2.2–2.6 | Autenticação JWT, isolamento, oficinas, assinaturas, plataforma, convites, auditoria; frontend completo verificado no browser; suite do backend sem execução limpa (rede) |
| 2026-11-18 | Fase 2 — reposição BD dev | Esquema `public` do Neon reposto (autorizado; sem dados); migrations aplicadas e verificadas |
| 2026-11-18 | Fase 1 — modo sem Docker | ADR-0015: Neon + Redis opcional; 20 testes backend (incl. BD real) e 26 frontend a passar; app verificada ponta-a-ponta no browser |
