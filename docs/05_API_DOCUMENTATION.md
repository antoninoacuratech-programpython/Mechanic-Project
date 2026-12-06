# 05 — Documentação da API

> Estado: **convenções e catálogo planeado** (Fase 0). Nenhum endpoint está implementado. A referência oficial de cada endpoint será o schema OpenAPI gerado automaticamente (`/api/schema/`, Swagger em `/api/docs/`) a partir da Fase 1. Este documento mantém as convenções e o índice de recursos, actualizado em cada fase.

## 1. Princípios
- REST sobre JSON, UTF-8, `snake_case` nos campos.
- Prefixo e versão: `/api/v1/`. Alterações incompatíveis → `/api/v2/`.
- Identificadores públicos: UUID. Números legíveis (`number`) apenas para apresentação e pesquisa.
- O tenant **nunca** é enviado pelo cliente; é derivado do token (ver §3).
- Datas em ISO 8601 com fuso (`2026-11-18T09:30:00+01:00`); datas sem hora `YYYY-MM-DD`.
- Valores monetários como **string decimal** (`"125000.00"`) para evitar perda de precisão em JavaScript.

## 2. Namespaces

| Prefixo | Público | Notas |
|---|---|---|
| `/api/v1/auth/` | Todos | Autenticação e sessão |
| `/api/v1/` (recursos) | Staff de tenant | Todos filtrados por tenant e permissões |
| `/api/v1/portal/` | Cliente | Serializers próprios sem dados internos |
| `/api/v1/platform/` | Super Admin | Gestão de tenants e planos; auditado |
| `/api/schema/`, `/api/docs/` | Dev / autenticado em prod | OpenAPI |
| `/api/health/` | Infra | Liveness/readiness |

## 3. Autenticação

| Método | Endpoint | Descrição |
|---|---|---|
| POST | `/auth/login/` ✅ | `{email, password, client: "web"\|"mobile"}` → `{access, access_expires_at, refresh?, session}` |
| POST | `/auth/select-tenant/` ✅ | `{membership_id}` → tokens novos associados à empresa (só vínculos do próprio utilizador; 404 caso contrário) |
| POST | `/auth/refresh/` ✅ | Rotação: refresh no corpo (mobile) ou no cookie + cabeçalho `X-Requested-With` (Web) |
| POST | `/auth/logout/` ✅ | Revoga o refresh e apaga o cookie (204, idempotente) |
| GET | `/auth/me/` ✅ | `session`: utilizador, membership activa, lista de memberships, `requires_tenant_selection`. Permissões efectivas: Tarefa 2.3 |
| POST | `/auth/password/forgot/` | Envia e-mail (resposta sempre `204`, sem revelar existência) |
| POST | `/auth/password/reset/` | `{token, new_password}` |
| POST | `/auth/password/change/` | Utilizador autenticado |
| POST | `/auth/invitations/accept/` | Aceitar convite |

- Access token: 15 min. Refresh: 7 dias (mobile 30 dias), rotação com blacklist.
- Web: refresh em cookie `HttpOnly; Secure; SameSite=Strict` com path `/api/v1/auth/`; access token apenas em memória (ADR-0007).
- Mobile: tokens em `expo-secure-store`.
- Claims do access token: `user_id`, `mid` (membership), `tv` (token_version), `cl` (web/mobile). Perfil e oficinas são **sempre** relidos do servidor, nunca confiados do token (sem cache na v1; a reavaliar se o desempenho o exigir).

**Implementado na Tarefa 2.2** (`apps/accounts`):
- Login: com exactamente uma empresa utilizável a sessão fica associada a ela; com várias, `session.requires_tenant_selection = true`. O Super Administrador não tem empresa.
- Códigos de erro: `INVALID_CREDENTIALS` (401, mensagem idêntica para e-mail inexistente, palavra-passe errada e conta inactiva), `NO_MEMBERSHIP` (403), `TENANT_SUSPENDED` (403), `TOKEN_NOT_VALID` (401), `SESSION_REVOKED` (401, após `revoke_all_sessions`), `MEMBERSHIP_REVOKED` (401, vínculo desactivado), `CSRF_CHECK_FAILED` (403, cookie sem `X-Requested-With`), `MEMBERSHIP_NOT_FOUND` (404).
- Reutilização de um refresh já rodado → 401 (bloqueio `SELECT … FOR UPDATE` no registo do token).
- Bloqueio por tentativas falhadas: Tarefa 2.5.

## 4. Formato de erros

```json
{
  "error": {
    "code": "INVALID_TRANSITION",
    "message": "Não é possível passar a ordem de CONCLUIDA para EM_EXECUCAO.",
    "details": { "from": "CONCLUIDA", "to": "EM_EXECUCAO" },
    "fields": { "vehicle": ["Veículo inválido."] },
    "request_id": "c1f7…"
  }
}
```

| HTTP | Uso |
|---|---|
| 400 | Validação (`VALIDATION_ERROR`, `fields` preenchido) |
| 401 | Não autenticado / token inválido |
| 403 | Autenticado sem permissão (`PERMISSION_DENIED`), tenant suspenso (`TENANT_SUSPENDED`), limite de plano (`PLAN_LIMIT_REACHED`) |
| 404 | Inexistente **ou de outro tenant** (nunca 403, para não revelar existência) |
| 409 | Conflito de estado ou concorrência (`INVALID_TRANSITION`, `INSUFFICIENT_STOCK`, `VERSION_CONFLICT`) |
| 429 | Rate limit |
| 5xx | Erro interno — mensagem genérica, detalhe apenas em logs |

Implementação (Fase 1): `apps/core/exceptions.py` — `api_exception_handler` (views DRF), `DomainError` (regras de negócio, 409 por omissão, `code` estável) e `handler404`/`handler500` que devolvem este formato para rotas `/api/` inexistentes. Todas as respostas têm o cabeçalho `X-Request-ID`, igual a `error.request_id`.

## 5. Listagens

```
GET /api/v1/service-orders/?page=2&page_size=20&status=EM_EXECUCAO&workshop=<uuid>&search=LD-12&ordering=-received_at
```
```json
{ "count": 120, "next": "…?page=3", "previous": "…?page=1", "results": [ … ] }
```
- `page_size` padrão 20, máximo 100.
- `search` em campos documentados por recurso; `ordering` apenas em campos permitidos.
- Filtros de datas: `<campo>_from`, `<campo>_to`.

## 6. Acções de domínio
Mudanças de estado e operações com regras não são `PATCH` genéricos, mas acções explícitas:
`POST /service-orders/{id}/transition/ {"to": "EM_EXECUCAO", "reason": "…", "version": 3}`.

## 7. Concorrência e idempotência
- Recursos editáveis concorrentemente expõem `version`; `PATCH` com `version` desactualizada → `409 VERSION_CONFLICT`.
- `Idempotency-Key` (UUID) aceite em criação de pagamentos, movimentos de stock e recepções de compra; repetição devolve a resposta original.

## 8. Catálogo de recursos planeados

| Fase | Recurso | Endpoints principais |
|---|---|---|
| 1 ✅ | Saúde | **Implementado:** `GET /api/health/live/` (200 `{"status":"ok"}`, sem dependências) e `GET /api/health/ready/` (200 ou 503 com `{"status","components":{"database","redis"}}`; cada componente é `ok`, `unavailable` ou `not_configured` — este último só para o Redis em desenvolvimento local, e não causa 503). Públicos. Não revelam detalhes de erro. |
| 2 | Auth | ver §3 |
| 2 ✅ | Empresa | `GET/PATCH /tenant/` (dados + configurações; NIF/estado/plano não editáveis; tenant.view / tenant.change), `GET /tenant/subscription/` (plano, estado, utilização; subscription.view) |
| 2 ✅ | Oficinas | `GET/POST /workshops/`, `GET/PATCH /workshops/{id}/`, `POST /workshops/{id}/deactivate/`, `POST /workshops/{id}/activate/` (sem DELETE). Pesquisa `?search=`, ordenação `?ordering=`, paginação. Ver: toda a equipa (só oficinas atribuídas, salvo acesso global); gerir: Proprietário/Administrador |
| 2 ✅ | Equipa | `GET /users/`, `GET/PATCH /users/{id}/` (perfil, acesso global), `POST /users/{id}/deactivate/` e `/activate/`, `GET/PUT /users/{id}/workshops/`; `GET/POST /invitations/`, `POST /invitations/{id}/revoke/`; públicos: `GET /auth/invitations/preview/?token=`, `POST /auth/invitations/accept/`, `POST /auth/password/forgot/`, `/auth/password/reset/`; autenticado: `/auth/password/change/` |
| 2 ✅ | Plataforma | `GET/POST /platform/plans/`, `GET/PATCH /platform/plans/{id}/`; `GET/POST /platform/tenants/` (adesão), `GET /platform/tenants/{id}/`, `/usage/`, `POST .../activate/`, `/suspend/`, `/reactivate/`, `/cancel/`, `/change-plan/` (apenas Super Administrador; todas as acções auditadas) |
| 3 ✅ | Clientes | `GET/POST /customers/` (`?search=` nome, telefone, NIF, e-mail ou matrícula; `?is_active=`), `GET/PATCH /customers/{id}/` (detalhe inclui contactos), `POST /customers/{id}/deactivate/` e `/activate/`; `GET/POST /customer-contacts/` (`?customer=`), `GET/PATCH/DELETE /customer-contacts/{id}/`. Criação com telefone repetido devolve 409 `POSSIBLE_DUPLICATE_CUSTOMER` até ser reenviada com `confirm_duplicate: true`. Ver: toda a equipa; gerir: Proprietário/Administrador/Gerente/Rececionista; desactivar: gestão. *Planeado:* `/customers/{id}/history/`, `portal-access` |
| 3 ✅ | Veículos | `GET/POST /vehicles/` (`?search=`, `?customer=`, `?is_active=`), `GET/PATCH /vehicles/{id}/` (detalhe inclui proprietários; edição não muda proprietário nem km), `POST /vehicles/{id}/transfer/`, `GET/POST /vehicles/{id}/mileage/` (redução exige `override_reason` — 409 `MILEAGE_DECREASE_REQUIRES_REASON`), `POST /vehicles/{id}/deactivate/` e `/activate/`. *Planeado:* `/vehicles/{id}/history/`, catálogo `/vehicle-makes/`, `/vehicle-models/` |
| 3 ✅ | Agendamentos | `GET/POST /appointments/` (calendário: `?start_from&start_to`, máx. 62 dias, até 500 por página; filtros `workshop`, `mechanic`, `status` (lista separada por vírgulas), `vehicle`, `customer`), `GET/PATCH /appointments/{id}/` (só Agendado/Confirmado — 409 `APPOINTMENT_LOCKED`), `POST /appointments/{id}/transition/` (`to`, `reason`). 409 `APPOINTMENT_CONFLICTS` com `details.conflicts` (OVERLAP, ABSENCE, OUTSIDE_SCHEDULE) até reenviar com `confirm_conflicts: true`; 409 `INVALID_TRANSITION`, `APPOINTMENT_NOT_STARTED`. Cancelar exige `reason` e `appointments.cancel`. Cada agendamento traz `allowed_transitions`. *Planeado (3.5/3.6):* `/{id}/convert/` para diagnóstico ou OS |
| 3 ✅ | Diagnósticos | `GET/POST /diagnostics/` (`?status&vehicle&customer&workshop&search`), `GET/PATCH /diagnostics/{id}/` (detalhe com checklist, sintomas, problemas, resultados, fotos; `symptoms`/`findings`/`results` substituem as listas; só em curso — 409 `DIAGNOSTIC_LOCKED`), `POST /{id}/conclude/` (exige `technical_diagnosis`), `POST /{id}/reopen/` (`diagnostics.reopen`), `GET/POST /{id}/photos/` (multipart `file` + `caption`); `GET /diagnostic-photos/` (`?diagnostic`), `GET/DELETE /diagnostic-photos/{id}/`, `GET /diagnostic-photos/{id}/content/` (imagem, só após verificar empresa/oficina/permissão); `GET/POST /inspection-templates/`, `GET/PATCH /inspection-templates/{id}/`. Abrir com `appointment` preenche os dados e põe o agendamento Em atendimento (409 `APPOINTMENT_ALREADY_DIAGNOSED`); quilometragem inferior exige `mileage_override_reason`; Mecânico sem perfil: 409 `MECHANIC_PROFILE_REQUIRED`. Os agendamentos passam a expor `diagnostic_id`. *Planeado (3.6):* gerar orçamento a partir do diagnóstico |
| 3 ✅ | Catálogo de serviços | `GET/POST /service-categories/`, `PATCH /service-categories/{id}/`; `GET/POST /service-items/` (`?search&category&is_active`), `PATCH /service-items/{id}/`. Ver: equipa; gerir: gestão. Mudar preços não altera documentos emitidos |
| 3 ✅ | Orçamentos | `GET/POST /quotes/` (com `service_order`, `diagnostic` ou oficina/cliente/veículo; `items` com preço/descrição do catálogo quando omitidos e taxa da empresa — 409 `VAT_RATE_NOT_CONFIGURED`), `GET/PATCH /quotes/{id}/` (`items` substitui; editar enviado cria revisão; aprovado/rejeitado 409 `QUOTE_LOCKED`), `POST /{id}/send/` (409 `DISCOUNT_APPROVAL_REQUIRED` acima do limite de desconto de quem envia), `POST /{id}/decide/` (`approve`, `channel`, `decided_by_name` obrigatório, `reason`; 409 `QUOTE_EXPIRED`), `POST /{id}/request-discount/` (`note`), `POST /{id}/decide-discount/` (`approve`, `note`; `quotes.approve_discount`; 403 `SELF_APPROVAL_NOT_ALLOWED`), `GET/POST /{id}/decision-proof/` (multipart `file`, imagem ou PDF; 409 `QUOTE_NOT_DECIDED`, `PROOF_ALREADY_STORED`), `POST /{id}/create-order/`. Filtros `?status` (vírgulas) e `?discount_approval`. Totais calculados só no servidor (ADR-0008). Documentos não fiscais (ADR-0011) |
| 3 ✅ | OS | `GET/POST /service-orders/` (`?status` com vírgulas, `search`; abrir com `diagnostic` ou oficina/cliente/veículo + `mileage_in`; limite mensal do plano), `GET/PATCH /service-orders/{id}/` (detalhe com linhas, tarefas, histórico, orçamentos, `allowed_transitions`), `POST /{id}/transition/` (`to`, `reason`, `mileage_out`; permissão por destino), `POST /{id}/reopen/`, `POST /{id}/issue-parts/` e `/return-parts/` (`lines`: `item`, `quantity`; `reason` na devolução; permissão `inventory.issue`; RF-SOR-10). Linhas de peça podem ter `part` (peça do inventário: descrição e preço de venda por omissão; copiada do orçamento para a OS); as linhas da OS expõem `issued_quantity`. Erros: `INVALID_TRANSITION`, `ORDER_NO_TASKS`, `ORDER_TASKS_PENDING`, `ORDER_CLOSED`, `QUOTE_PENDING_FOR_ORDER`, `ORDER_NOT_IN_PROGRESS`, `PART_QUANTITY_EXCEEDED`, `INSUFFICIENT_STOCK`, `ORDER_HAS_ISSUED_PARTS` (cancelar com peças aplicadas). Recepção: campos `customer_complaint`, `fuel_level` (`RESERVA`, `QUARTER`, `HALF`, `THREE_QUARTERS`, `FULL`), `condition_notes`, `belongings` (criar/PATCH); `POST /{id}/validate-reception/`; `GET/POST /{id}/reception-photos/` (multipart `file`, `caption`), `GET /reception-photos/{id}/content/`, `DELETE /reception-photos/{id}/`; erros `RECEPTION_VALIDATED`, `PHOTO_LIMIT_REACHED`. `POST /{id}/exceptional-start/` (`reason`; `service_orders.authorize_exception`): passa a Aprovada sem orçamento aprovado. Controlo de qualidade: `GET /service-orders/quality-checklist/`, `POST /{id}/quality-check/` (`approve`, `items`, `notes`, `road_test`, `mileage_out`; único caminho para sair de `CONTROLO_QUALIDADE`; 403 `SELF_INSPECTION_NOT_ALLOWED`). Pedidos de peças: `GET/POST /part-requests/` (`service_order`, `item`, `task`, `quantity`, `note`; `?status` com vírgulas, `?service_order`), `POST /part-requests/{id}/validate/` (`approve`, `note`), `/reserve/`, `/deliver/`, `/cancel/` (`reason`); estados `PENDENTE`, `VALIDADO`, `RESERVADO`, `SEM_STOCK`, `ENTREGUE`, `REJEITADO`, `CANCELADO`; erros `PART_QUANTITY_EXCEEDED`, `STOCK_RESERVED`, `INSUFFICIENT_STOCK`. Compras: `GET/POST/PATCH /suppliers/`, `GET/POST/PATCH /purchase-orders/` (`?status` com vírgulas, `?supplier`, `?search`), `POST /purchase-orders/{id}/submit/`, `/decide/` (`approve`, `note`), `/cancel/` (`reason`), `/receive/` (`lines`: `item`, `quantity`, `unit_cost`; `supplier_document`); estados `RASCUNHO`, `PENDENTE`, `APROVADO`, `PARCIAL`, `RECEBIDO`, `REJEITADO`, `CANCELADO` |
| 3 ✅ | Tarefas | `GET/POST /tasks/` (`?service_order&mechanic&status`; o Mecânico só vê as suas), `PATCH/DELETE /tasks/{id}/`, `POST /{id}/start/`, `/pause/`, `/complete/` (tempo acumulado; uma tarefa em curso por mecânico — 409 `TASK_ALREADY_RUNNING`; OS em execução — 409 `ORDER_NOT_IN_PROGRESS`) |
| 3 ✅ | Mecânicos | `GET/POST /mechanics/` (`?search=`, `?workshop=`, `?specialty=`, `?is_active=`), `GET/PATCH /mechanics/{id}/` (`specialties` substitui a lista), `GET /mechanics/candidates/` (membros que podem ser ligados), `GET/PUT /mechanics/{id}/schedule/`, `POST /mechanics/{id}/deactivate/` e `/activate/`; `GET/POST /mechanic-absences/` (`?mechanic=&from=&to=`), `GET/DELETE /mechanic-absences/{id}/`; `GET/POST /specialties/`, `PATCH /specialties/{id}/`. Só oficinas acessíveis; `hourly_cost` só com `mechanics.cost`. Erros: 409 `MECHANIC_USER_LINKED`, `MECHANIC_CODE_EXISTS`, `WORKSHOP_INACTIVE`, `ABSENCE_OVERLAP`, `MECHANIC_INACTIVE`, `SPECIALTY_EXISTS`; 400 `SCHEDULE_OVERLAP`, `SCHEDULE_INVALID`. *Planeado (com as OS, 3.6):* `/mechanics/{id}/tasks/`, histórico de trabalhos |
| 4 ✅ | Inventário | `GET/POST /part-categories/`, `PATCH /part-categories/{id}/`; `GET/POST /parts/` (`?search&category&is_active&workshop`; `total_quantity` soma as oficinas acessíveis; SKU único — 409 `PART_SKU_EXISTS`), `GET/PATCH /parts/{id}/` (detalhe com `levels` por oficina), `POST /parts/{id}/receive/` (`workshop`, `quantity`, `unit_cost`; recalcula o custo médio ponderado), `/adjust/` (`delta` com sinal, `reason` obrigatório), `/transfer/` (`source`, `target`, `quantity`; dois movimentos ligados por `transfer_group_id` — substitui o `/stock-transfers/` planeado), `/level/` (`min_stock` por oficina ou null = o da peça, `location`); `GET /stock-levels/` (`?workshop&low=true&search`); `GET /stock-movements/` (`?part&workshop&type&from&to`), `POST /stock-movements/{id}/reverse/` (`reason`; 409 `MOVEMENT_ALREADY_REVERSED`, `MOVEMENT_NOT_REVERSIBLE`); `GET/POST /stock-counts/` (uma aberta por oficina — 409 `COUNT_ALREADY_OPEN`), `GET /stock-counts/{id}/`, `POST /{id}/record/` (`lines`: `part`, `counted_quantity`), `POST /{id}/close/` (gera ajustes; 409 `COUNT_CLOSED`); `GET/POST /tools/` (`?workshop&condition`; 409 `TOOL_CODE_EXISTS`), `PATCH /tools/{id}/`. Stock negativo recusado (409 `INSUFFICIENT_STOCK`) salvo `allow_negative_stock` da empresa. Permissões: ver `inventory.view` (equipa); peças/ferramentas `inventory.manage`; entradas, ajustes, transferências, correcções e contagens `inventory.adjust` (gestão); saídas para OS `inventory.issue` (com RF-SOR-10) |
| 4 | Fornecedores | `/suppliers/`, `/purchase-orders/`, `/{id}/receive/` |
| 4 ✅ | Facturação e caixa | `GET/POST /invoices/` (emitir de OS concluída: `service_order`, `due_date`, `notes`, `fiscal_number`; `?status` com vírgulas, `?service_order`, `?customer`, `?search`), `GET /invoices/{id}/` (linhas, pagamentos), `POST /invoices/{id}/pay/` (`amount`, `method` `NUMERARIO`/`MULTICAIXA`/`TRANSFERENCIA`/`OUTRO`, `reference`), `/fiscal-number/`, `/credit/` (`reason`, `due_date`; Direcção), `/cancel/` (`reason`; Direcção), `GET /invoices/debts/`; `GET /payments/` (`?date`, `?invoice`, `?method`, `?search`), `GET /payments/{id}/`, `POST /payments/{id}/reverse/` (`reason`; Direcção), `GET /payments/summary/?date=`. Estados `EMITIDA`, `PARCIAL`, `PAGA`, `ANULADA`. Erros `ORDER_NOT_COMPLETED`, `INVOICE_EXISTS`, `INVOICE_EMPTY`, `INVOICE_NOT_OPEN`, `PAYMENT_EXCEEDS_BALANCE`, `PAYMENT_ALREADY_REVERSED`, `INVOICE_HAS_PAYMENTS`; na OS `DELIVERY_NOT_INVOICED`, `DELIVERY_NOT_PAID`, `ORDER_INVOICED`. Lista de OS: `billing` e `?invoiced=true/false`. Permissões `billing.view` (Direcção, Recepção, Caixa), `billing.issue`/`billing.receive` (Direcção, Caixa), `billing.reverse`/`billing.cancel`/`billing.credit` (Direcção) |
| 4 | Despesas | `/expense-categories/`, `/expenses/` (planeado) |
| 5 | Dashboard | `GET /dashboard/summary/?period=30d&workshop=` , `/dashboard/financial-trend/`, `/dashboard/top-services/`, `/dashboard/top-mechanics/` |
| 5 ✅ | Relatórios | `GET /reports/orders/` (`reports.orders`), `/reports/financial/` (`reports.financial`), `/reports/productivity/` (`reports.productivity`; o Mecânico só recebe a sua linha), `/reports/inventory/` (`reports.inventory`); todos com `?from&to` (AAAA-MM-DD; por omissão o mês corrente; máximo um ano; 400 se inválido). *Planeado:* exportação (`POST /reports/exports/`) |
| 5 ✅ | Auditoria | `GET /audit-logs/` (`audit.view`; `?action` prefixo, `?actor`, `?entity_type`, `?entity_id`, `?from`, `?to`, `?search`), `GET /audit-logs/{id}/`, `GET /audit-logs/actions/`; só leitura |
| 5 ✅ | Recursos humanos | `GET/POST /hr/compensations/` (`user` ou `mechanic`, `base_salary`, `commission_rate`, `valid_from`, `notes`; `?user`, `?mechanic`; 409 `COMPENSATION_DATE_EXISTS`, 403 `ROLE_NOT_ALLOWED`), `GET /hr/compensations/staff/`, `GET /hr/compensations/payroll/?month=AAAA-MM`; permissões `hr.view`/`hr.manage` (Direcção) |
| 6 | Notificações | `/notifications/`, `POST /{id}/read/`, `POST /read-all/`, `/notification-preferences/`, `/push-devices/` |
| 6 | Portal | `/portal/companies/`, `/portal/vehicles/`, `/portal/service-orders/`, `/portal/quotes/{id}/approve/`, `/portal/payments/` |
| — | Ficheiros | `GET /files/{id}/` (download autenticado, verifica tenant e permissão do objecto-pai) |

## 9. Regras de documentação de endpoints
Cada endpoint deve ter no OpenAPI: resumo em português, tag do módulo, permissões necessárias (na descrição), parâmetros de filtro, exemplos de pedido/resposta e códigos de erro possíveis. Endpoint sem documentação = tarefa não concluída.
