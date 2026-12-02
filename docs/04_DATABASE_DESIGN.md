# 04 — Desenho da Base de Dados

> Estado: **modelo conceptual** (Fase 0), com modelos físicos implementados progressivamente. Ver §6 para o que já existe e para os ajustes feitos na implementação.

## 1. Convenções

| Tema | Convenção |
|---|---|
| Motor | PostgreSQL 16, base partilhada, isolamento lógico por `tenant_id` |
| Chave primária | `id UUID` (v4) — exposto na API (ADR-0004) |
| Tabelas | `<app>_<modelo>` (padrão Django), nomes de modelos em inglês, singular |
| Campos comuns | `created_at`, `updated_at` (UTC); `created_by`, `updated_by` onde relevante |
| Multi-tenant | Toda a entidade operacional tem `tenant_id NOT NULL` + índice; entidades de oficina têm também `workshop_id` |
| Unicidade | Sempre composta com `tenant_id` (ex.: `UNIQUE(tenant_id, plate_normalized)`) |
| Dinheiro | `NUMERIC(16,2)`; quantidades `NUMERIC(12,3)` (peças vendidas ao litro/metro) |
| Enumerações | `TextChoices` do Django guardados como `VARCHAR` em MAIÚSCULAS (`EM_EXECUCAO`) |
| Eliminação | Soft delete (`is_active` / `archived_at`) em entidades com histórico |
| Imutáveis | `StockMovement`, `AuditLog`, `ServiceOrderStatusHistory`, `Payment` (anula-se, não se apaga) |
| Snapshots | Linhas de orçamento/OS guardam descrição e preços copiados no momento |

### Modelos abstractos (core)

| Abstracto | Campos |
|---|---|
| `UUIDModel` | `id` |
| `TimeStampedModel` | `created_at`, `updated_at` |
| `TenantOwnedModel` | `UUIDModel` + `TimeStampedModel` + `tenant` (FK protegida, não editável) |
| `WorkshopOwnedModel` | `TenantOwnedModel` + `workshop` (FK) |
| `AuthoredModel` (mixin) | `created_by`, `updated_by` (FK `User`, null) |

## 2. Visão geral das relações (núcleo)

```mermaid
erDiagram
    TENANT ||--o{ WORKSHOP : possui
    TENANT ||--|| SUBSCRIPTION : tem
    PLAN ||--o{ SUBSCRIPTION : define
    TENANT ||--o{ MEMBERSHIP : agrega
    USER ||--o{ MEMBERSHIP : pertence
    MEMBERSHIP }o--o{ WORKSHOP : "acesso a"
    TENANT ||--o{ CUSTOMER : possui
    CUSTOMER ||--o{ VEHICLE : "é proprietário"
    CUSTOMER ||--o| CUSTOMER_PORTAL_ACCESS : "acede via"
    USER ||--o{ CUSTOMER_PORTAL_ACCESS : usa
    WORKSHOP ||--o{ MECHANIC : emprega
    WORKSHOP ||--o{ APPOINTMENT : agenda
    VEHICLE ||--o{ APPOINTMENT : refere
    VEHICLE ||--o{ DIAGNOSTIC : recebe
    DIAGNOSTIC ||--o{ QUOTE : origina
    QUOTE ||--o| SERVICE_ORDER : aprova
    VEHICLE ||--o{ SERVICE_ORDER : recebe
    SERVICE_ORDER ||--o{ SERVICE_ORDER_ITEM : contém
    SERVICE_ORDER ||--o{ SERVICE_ORDER_TASK : divide
    MECHANIC ||--o{ SERVICE_ORDER_TASK : executa
    SERVICE_ORDER_ITEM }o--o| PART : usa
    PART ||--o{ STOCK_LEVEL : "stock por oficina"
    PART ||--o{ STOCK_MOVEMENT : movimenta
    SERVICE_ORDER ||--o| RECEIVABLE : gera
    RECEIVABLE ||--o{ PAYMENT : liquida
    SUPPLIER ||--o{ PURCHASE_ORDER : recebe
    PURCHASE_ORDER ||--o{ GOODS_RECEIPT : "é recebida"
    GOODS_RECEIPT ||--o{ STOCK_MOVEMENT : gera
    WORKSHOP ||--o{ EXPENSE : regista
```

## 3. Modelos por domínio

### 3.1 Plataforma — core, tenants, subscriptions, accounts

```mermaid
erDiagram
    TENANT {
        uuid id PK
        string legal_name
        string trade_name
        string nif "único na plataforma"
        string slug "único"
        string status "EM_TESTE|ACTIVA|SUSPENSA|CANCELADA"
        string email
        string phone
        datetime created_at
    }
    TENANT_SETTINGS {
        uuid tenant_id PK,FK
        string currency "AOA"
        string timezone "Africa/Luanda"
        string locale "pt-AO"
        decimal default_vat_rate
        bool allow_negative_stock
        int quote_validity_days
    }
    PLAN {
        uuid id PK
        string code "único"
        string name
        decimal monthly_price
        int max_workshops
        int max_users
        int max_orders_month
        int max_storage_mb
        bool is_active
    }
    SUBSCRIPTION {
        uuid id PK
        uuid tenant_id FK "único"
        uuid plan_id FK
        string status "TRIAL|ACTIVE|PAST_DUE|SUSPENDED|CANCELLED"
        date current_period_start
        date current_period_end
        date trial_ends_at
    }
    USER {
        uuid id PK
        string email "único (case-insensitive)"
        string password
        string first_name
        string last_name
        string phone
        bool is_active
        bool is_platform_admin
        datetime last_login
    }
    MEMBERSHIP {
        uuid id PK
        uuid tenant_id FK
        uuid user_id FK
        string role "OWNER|ADMIN|MANAGER|RECEPTIONIST|WORKSHOP_CHIEF|MECHANIC|FINANCE|CUSTOMER"
        bool all_workshops
        bool is_active
    }
    MEMBERSHIP_WORKSHOP {
        uuid membership_id FK
        uuid workshop_id FK
    }
    INVITATION {
        uuid id PK
        uuid tenant_id FK
        string email
        string role
        string token_hash
        datetime expires_at
        datetime accepted_at
    }
    AUDIT_LOG {
        uuid id PK
        uuid tenant_id FK "null para acções de plataforma"
        uuid actor_id FK
        string action
        string entity_type
        uuid entity_id
        json changes
        inet ip
        string user_agent
        string request_id
        datetime created_at
    }
    STORED_FILE {
        uuid id PK
        uuid tenant_id FK
        string path
        string original_name
        string mime_type
        int size_bytes
        string checksum_sha256
        uuid uploaded_by FK
    }
    DOCUMENT_SEQUENCE {
        uuid id PK
        uuid tenant_id FK
        uuid workshop_id FK
        string doc_type "SERVICE_ORDER|QUOTE|PURCHASE_ORDER|RECEIPT"
        int year
        int last_value
    }
    TENANT ||--|| TENANT_SETTINGS : tem
    TENANT ||--|| SUBSCRIPTION : tem
    PLAN ||--o{ SUBSCRIPTION : ""
    TENANT ||--o{ MEMBERSHIP : ""
    USER ||--o{ MEMBERSHIP : ""
    MEMBERSHIP ||--o{ MEMBERSHIP_WORKSHOP : ""
    TENANT ||--o{ INVITATION : ""
    TENANT ||--o{ AUDIT_LOG : ""
    TENANT ||--o{ STORED_FILE : ""
    TENANT ||--o{ DOCUMENT_SEQUENCE : ""
```

Restrições:
- `MEMBERSHIP`: `UNIQUE(tenant_id, user_id)`; regra de negócio v1: um utilizador tem no máximo **uma** membership de staff activa (perfis ≠ `CUSTOMER`); pode ter várias memberships `CUSTOMER` (uma por empresa).
- `SUPER ADMIN` = `User.is_platform_admin = true`, sem membership.
- `DOCUMENT_SEQUENCE`: `UNIQUE(tenant_id, workshop_id, doc_type, year)`; incremento com `SELECT … FOR UPDATE`.

### 3.2 Cadastros base — workshops, customers, vehicles, mechanics

```mermaid
erDiagram
    WORKSHOP {
        uuid id PK
        uuid tenant_id FK
        string name
        string code "UNIQUE(tenant, code) — prefixo de documentos"
        string address
        string province
        string municipality
        string phone
        string email
        bool is_headquarters
        bool is_active
    }
    WORKSHOP_SETTINGS {
        uuid workshop_id PK,FK
        json opening_hours
        decimal labour_hourly_rate
        decimal default_vat_rate "null = usa tenant"
    }
    CUSTOMER {
        uuid id PK
        uuid tenant_id FK
        string customer_type "INDIVIDUAL|COMPANY"
        string name
        string nif
        string id_document_number
        string phone "normalizado E.164"
        string email
        string address
        text notes "interno"
        bool marketing_consent
        bool is_active
    }
    CUSTOMER_CONTACT {
        uuid id PK
        uuid tenant_id FK
        uuid customer_id FK
        string name
        string role
        string phone
        string email
    }
    CUSTOMER_PORTAL_ACCESS {
        uuid id PK
        uuid tenant_id FK
        uuid customer_id FK "único"
        uuid membership_id FK "único"
        datetime granted_at
        datetime revoked_at
    }
    VEHICLE_MAKE {
        uuid id PK
        string name "catálogo global"
    }
    VEHICLE_MODEL {
        uuid id PK
        uuid make_id FK
        string name
    }
    VEHICLE {
        uuid id PK
        uuid tenant_id FK
        uuid customer_id FK "proprietário actual"
        string plate
        string plate_normalized "UNIQUE(tenant, plate_normalized)"
        uuid make_id FK "null"
        uuid model_id FK "null"
        string make_text "fallback livre"
        string model_text
        int year
        string color
        string vin "UNIQUE(tenant, vin) se preenchido"
        string fuel_type "GASOLINA|GASOLEO|HIBRIDO|ELECTRICO|GPL|OUTRO"
        int current_mileage
        bool is_active
    }
    VEHICLE_OWNERSHIP {
        uuid id PK
        uuid tenant_id FK
        uuid vehicle_id FK
        uuid customer_id FK
        date start_date
        date end_date
    }
    MILEAGE_READING {
        uuid id PK
        uuid tenant_id FK
        uuid vehicle_id FK
        int value
        string source "DIAGNOSTIC|ORDER_IN|ORDER_OUT|MANUAL"
        uuid source_id
        string override_reason
        datetime recorded_at
    }
    SPECIALTY {
        uuid id PK
        uuid tenant_id FK
        string name
    }
    MECHANIC {
        uuid id PK
        uuid tenant_id FK
        uuid workshop_id FK
        uuid user_id FK "null — mecânico sem acesso à app"
        string full_name
        string phone
        string employee_code
        decimal hourly_cost "interno"
        bool is_active
    }
    MECHANIC_SPECIALTY {
        uuid mechanic_id FK
        uuid specialty_id FK
        string level "JUNIOR|PLENO|SENIOR"
    }
    WORK_SCHEDULE {
        uuid id PK
        uuid tenant_id FK
        uuid mechanic_id FK
        int weekday
        time start_time
        time end_time
    }
    ABSENCE {
        uuid id PK
        uuid tenant_id FK
        uuid mechanic_id FK
        datetime start_at
        datetime end_at
        string reason
    }
    WORKSHOP ||--|| WORKSHOP_SETTINGS : ""
    CUSTOMER ||--o{ CUSTOMER_CONTACT : ""
    CUSTOMER ||--o| CUSTOMER_PORTAL_ACCESS : ""
    CUSTOMER ||--o{ VEHICLE : ""
    VEHICLE_MAKE ||--o{ VEHICLE_MODEL : ""
    VEHICLE_MODEL ||--o{ VEHICLE : ""
    VEHICLE ||--o{ VEHICLE_OWNERSHIP : ""
    VEHICLE ||--o{ MILEAGE_READING : ""
    WORKSHOP ||--o{ MECHANIC : ""
    MECHANIC ||--o{ MECHANIC_SPECIALTY : ""
    SPECIALTY ||--o{ MECHANIC_SPECIALTY : ""
    MECHANIC ||--o{ WORK_SCHEDULE : ""
    MECHANIC ||--o{ ABSENCE : ""
```

Nota: clientes e veículos pertencem à **empresa** (não à oficina), para serem partilhados entre filiais.

### 3.3 Operação — appointments, diagnostics, service_orders

```mermaid
erDiagram
    APPOINTMENT {
        uuid id PK
        uuid tenant_id FK
        uuid workshop_id FK
        uuid customer_id FK
        uuid vehicle_id FK
        uuid service_item_id FK "null"
        uuid assigned_mechanic_id FK "null"
        datetime start_at
        datetime end_at
        string status
        text notes
    }
    DIAGNOSTIC {
        uuid id PK
        uuid tenant_id FK
        uuid workshop_id FK
        uuid vehicle_id FK
        uuid customer_id FK
        uuid appointment_id FK "null"
        uuid performed_by_id FK "Mechanic"
        int mileage_in
        text customer_complaint
        text technical_diagnosis
        text recommendations
        string status "EM_CURSO|CONCLUIDO"
    }
    DIAGNOSTIC_SYMPTOM {
        uuid id PK
        uuid diagnostic_id FK
        string description
    }
    INSPECTION_TEMPLATE {
        uuid id PK
        uuid tenant_id FK
        string name
    }
    INSPECTION_ITEM {
        uuid id PK
        uuid template_id FK
        string label
        string group
        int position
    }
    INSPECTION_RESULT {
        uuid id PK
        uuid diagnostic_id FK
        uuid item_id FK
        string condition "BOM|ATENCAO|URGENTE|NA"
        string note
    }
    DIAGNOSTIC_FINDING {
        uuid id PK
        uuid diagnostic_id FK
        string description
        string severity "BAIXA|MEDIA|ALTA|CRITICA"
        bool is_future_recommendation
    }
    DIAGNOSTIC_PHOTO {
        uuid id PK
        uuid diagnostic_id FK
        uuid file_id FK
        string caption
        bool visible_to_customer
    }
    SERVICE_CATEGORY {
        uuid id PK
        uuid tenant_id FK
        string name
    }
    SERVICE_CATALOG_ITEM {
        uuid id PK
        uuid tenant_id FK
        uuid category_id FK
        string code
        string name
        decimal default_price
        decimal estimated_hours
        bool is_active
    }
    QUOTE {
        uuid id PK
        uuid tenant_id FK
        uuid workshop_id FK
        string number "UNIQUE(tenant, number)"
        int revision
        uuid customer_id FK
        uuid vehicle_id FK
        uuid diagnostic_id FK "null"
        uuid service_order_id FK "null — trabalho adicional"
        string status
        date valid_until
        decimal subtotal
        decimal discount_total
        decimal tax_total
        decimal total
        datetime decided_at
        string decision_channel "PORTAL|TELEFONE|PRESENCIAL|EMAIL"
        uuid decided_by_id FK
        string rejection_reason
        int version
    }
    QUOTE_ITEM {
        uuid id PK
        uuid quote_id FK
        string item_type "LABOUR|PART|OTHER"
        uuid service_item_id FK "null"
        uuid part_id FK "null"
        string description "snapshot"
        decimal quantity
        decimal unit_price "snapshot"
        decimal discount
        decimal tax_rate
        decimal line_total
        int position
    }
    SERVICE_ORDER {
        uuid id PK
        uuid tenant_id FK
        uuid workshop_id FK
        string number "UNIQUE(tenant, number)"
        uuid customer_id FK
        uuid vehicle_id FK
        uuid diagnostic_id FK "null"
        string status
        string priority "BAIXA|NORMAL|ALTA|URGENTE"
        int mileage_in
        int mileage_out
        datetime received_at
        datetime promised_at
        datetime completed_at
        datetime delivered_at
        uuid responsible_id FK "Mechanic chefe"
        text customer_notes
        text internal_notes
        decimal total "calculado"
        int version
    }
    SERVICE_ORDER_ITEM {
        uuid id PK
        uuid service_order_id FK
        uuid quote_item_id FK "null"
        string item_type
        uuid service_item_id FK "null"
        uuid part_id FK "null"
        string description
        decimal quantity
        decimal unit_price
        decimal unit_cost "interno — custo de peça"
        decimal discount
        decimal tax_rate
        decimal line_total
        bool is_approved
    }
    SERVICE_ORDER_TASK {
        uuid id PK
        uuid service_order_id FK
        uuid mechanic_id FK
        uuid service_item_id FK "null"
        string title
        string status "PENDENTE|EM_CURSO|PAUSADA|CONCLUIDA"
        decimal estimated_hours
        decimal worked_hours
        datetime started_at
        datetime finished_at
    }
    SERVICE_ORDER_STATUS_HISTORY {
        uuid id PK
        uuid service_order_id FK
        string from_status
        string to_status
        uuid changed_by_id FK
        string reason
        datetime changed_at
    }
    APPOINTMENT ||--o| DIAGNOSTIC : ""
    DIAGNOSTIC ||--o{ DIAGNOSTIC_SYMPTOM : ""
    DIAGNOSTIC ||--o{ INSPECTION_RESULT : ""
    INSPECTION_TEMPLATE ||--o{ INSPECTION_ITEM : ""
    INSPECTION_ITEM ||--o{ INSPECTION_RESULT : ""
    DIAGNOSTIC ||--o{ DIAGNOSTIC_FINDING : ""
    DIAGNOSTIC ||--o{ DIAGNOSTIC_PHOTO : ""
    DIAGNOSTIC ||--o{ QUOTE : ""
    SERVICE_CATEGORY ||--o{ SERVICE_CATALOG_ITEM : ""
    QUOTE ||--o{ QUOTE_ITEM : ""
    SERVICE_ORDER ||--o{ QUOTE : "orçamentos (inicial + adicionais)"
    SERVICE_ORDER ||--o{ SERVICE_ORDER_ITEM : ""
    SERVICE_ORDER ||--o{ SERVICE_ORDER_TASK : ""
    SERVICE_ORDER ||--o{ SERVICE_ORDER_STATUS_HISTORY : ""
```

Tabelas-filho (`QUOTE_ITEM`, `SERVICE_ORDER_ITEM`, `SERVICE_ORDER_TASK`, …) também incluem `tenant_id` (desnormalizado) para permitir filtros e constraints directos e futura RLS.

### 3.4 Inventário, fornecedores e financeiro

```mermaid
erDiagram
    PART_CATEGORY {
        uuid id PK
        uuid tenant_id FK
        uuid parent_id FK "null"
        string name
    }
    PART {
        uuid id PK
        uuid tenant_id FK
        uuid category_id FK
        string sku "UNIQUE(tenant, sku)"
        string manufacturer_ref
        string name
        string brand
        string unit "UN|L|M|KG|JOGO"
        decimal average_cost
        decimal sale_price
        decimal min_stock "padrão"
        bool is_active
    }
    STOCK_LEVEL {
        uuid id PK
        uuid tenant_id FK
        uuid part_id FK
        uuid workshop_id FK
        decimal quantity "cache derivado dos movimentos"
        decimal min_stock "override por oficina"
        string location "prateleira"
    }
    STOCK_MOVEMENT {
        uuid id PK
        uuid tenant_id FK
        uuid workshop_id FK
        uuid part_id FK
        string movement_type "ENTRADA|SAIDA|AJUSTE_POS|AJUSTE_NEG|TRANSF_SAIDA|TRANSF_ENTRADA|DEVOLUCAO"
        decimal quantity "sempre positiva"
        decimal unit_cost
        decimal balance_after
        string reference_type "SERVICE_ORDER_ITEM|GOODS_RECEIPT_ITEM|STOCK_COUNT|TRANSFER|MANUAL"
        uuid reference_id
        uuid transfer_group_id "liga as 2 pernas"
        string reason
        uuid created_by_id FK
        datetime created_at
    }
    STOCK_COUNT {
        uuid id PK
        uuid tenant_id FK
        uuid workshop_id FK
        string status "ABERTA|FECHADA"
        datetime closed_at
    }
    TOOL {
        uuid id PK
        uuid tenant_id FK
        uuid workshop_id FK
        string code
        string name
        string condition
    }
    SUPPLIER {
        uuid id PK
        uuid tenant_id FK
        string name
        string nif
        string phone
        string email
        string payment_terms
        bool is_active
    }
    SUPPLIER_PART {
        uuid supplier_id FK
        uuid part_id FK
        string supplier_ref
        decimal last_price
    }
    PURCHASE_ORDER {
        uuid id PK
        uuid tenant_id FK
        uuid workshop_id FK
        uuid supplier_id FK
        string number
        string status
        date expected_date
        decimal total
    }
    PURCHASE_ORDER_ITEM {
        uuid id PK
        uuid purchase_order_id FK
        uuid part_id FK
        decimal quantity_ordered
        decimal quantity_received
        decimal unit_cost
    }
    GOODS_RECEIPT {
        uuid id PK
        uuid tenant_id FK
        uuid purchase_order_id FK
        string supplier_document_ref
        datetime received_at
        uuid received_by_id FK
    }
    GOODS_RECEIPT_ITEM {
        uuid id PK
        uuid goods_receipt_id FK
        uuid purchase_order_item_id FK
        decimal quantity
        decimal unit_cost
    }
    RECEIVABLE {
        uuid id PK
        uuid tenant_id FK
        uuid workshop_id FK
        uuid customer_id FK
        uuid service_order_id FK "UNIQUE se preenchido"
        string document_number
        decimal amount
        decimal amount_paid
        date issue_date
        date due_date
        string status
    }
    PAYMENT {
        uuid id PK
        uuid tenant_id FK
        uuid workshop_id FK
        uuid receivable_id FK
        decimal amount
        string method "NUMERARIO|TPA|TRANSFERENCIA|MULTICAIXA_EXPRESS|OUTRO"
        string reference
        datetime paid_at
        string status "VALIDO|ANULADO"
        string void_reason
        uuid voided_by_id FK
        string idempotency_key "UNIQUE(tenant, key)"
        uuid created_by_id FK
    }
    PAYMENT_ATTACHMENT {
        uuid payment_id FK
        uuid file_id FK
    }
    EXPENSE_CATEGORY {
        uuid id PK
        uuid tenant_id FK
        string name
    }
    EXPENSE {
        uuid id PK
        uuid tenant_id FK
        uuid workshop_id FK
        uuid category_id FK
        uuid supplier_id FK "null"
        uuid goods_receipt_id FK "null"
        string description
        decimal amount
        date expense_date
        date due_date
        string status "PENDENTE|PAGA|ANULADA"
        string payment_method
    }
    EXPENSE_ATTACHMENT {
        uuid expense_id FK
        uuid file_id FK
    }
    PART_CATEGORY ||--o{ PART : ""
    PART ||--o{ STOCK_LEVEL : ""
    PART ||--o{ STOCK_MOVEMENT : ""
    STOCK_COUNT ||--o{ STOCK_MOVEMENT : "ajustes"
    SUPPLIER ||--o{ SUPPLIER_PART : ""
    PART ||--o{ SUPPLIER_PART : ""
    SUPPLIER ||--o{ PURCHASE_ORDER : ""
    PURCHASE_ORDER ||--o{ PURCHASE_ORDER_ITEM : ""
    PURCHASE_ORDER ||--o{ GOODS_RECEIPT : ""
    GOODS_RECEIPT ||--o{ GOODS_RECEIPT_ITEM : ""
    GOODS_RECEIPT_ITEM ||--|| STOCK_MOVEMENT : gera
    RECEIVABLE ||--o{ PAYMENT : ""
    PAYMENT ||--o{ PAYMENT_ATTACHMENT : ""
    EXPENSE_CATEGORY ||--o{ EXPENSE : ""
    EXPENSE ||--o{ EXPENSE_ATTACHMENT : ""
```

Regras de integridade (ADR-0012):
- `STOCK_LEVEL.quantity` = Σ movimentos com sinal, mantido no mesmo `transaction.atomic` que cria o movimento, sob `SELECT … FOR UPDATE` da linha de `STOCK_LEVEL`.
- `CHECK (quantity >= 0)` em `STOCK_LEVEL`, excepto se a empresa permitir stock negativo (validação no service; constraint aplicada condicionalmente não é possível — fica no service + teste).
- `CHECK (amount > 0)` em `PAYMENT`; `amount_paid <= amount` em `RECEIVABLE` garantido no service sob lock.

### 3.5 Notificações e relatórios

| Entidade | Campos principais |
|---|---|
| `Notification` | `tenant`, `recipient(User)`, `event_type`, `title`, `body`, `target_type`, `target_id`, `read_at`, `created_at` |
| `NotificationPreference` | `user`, `tenant`, `event_type`, `channel (IN_APP|EMAIL|PUSH)`, `enabled` |
| `PushDevice` | `user`, `platform`, `token`, `last_seen_at` |
| `EmailOutbox` | `tenant`, `to`, `subject`, `template`, `context`, `status`, `attempts`, `last_error` |
| `ReportExport` | `tenant`, `requested_by`, `report_type`, `params(json)`, `format`, `status`, `file`, `expires_at` |

## 4. Índices previstos (principais)

| Tabela | Índice | Motivo |
|---|---|---|
| todas as tenant-owned | `(tenant_id)` + `(tenant_id, created_at DESC)` | Listagens |
| customer | `(tenant_id, phone)`, `(tenant_id, nif)`, GIN trigram em `name` | Pesquisa (extensão `pg_trgm` — PostgreSQL nativo) |
| vehicle | `UNIQUE(tenant_id, plate_normalized)` | Pesquisa por matrícula |
| service_order | `(tenant_id, workshop_id, status)`, `(tenant_id, completed_at)` | Dashboard |
| stock_movement | `(tenant_id, part_id, created_at)` | Histórico |
| payment | `(tenant_id, paid_at)` | Receita por período |
| audit_log | `(tenant_id, created_at)`, `(entity_type, entity_id)` | Consulta |

## 5. Estratégia de migrations
- Uma migration por alteração lógica, com nome descritivo.
- Proibidas migrations destrutivas (remoção de colunas/tabelas com dados, alteração de tipo com perda) sem autorização explícita — usar o padrão *expand → migrate → contract* em releases separadas.
- Migrations de dados separadas das de esquema.
- Testadas em cópia anonimizada de produção antes do deploy (a partir da Fase 7).

## 6. Implementação física (actualizado por tarefa)

### Tarefa 2.1 — 2026-11-18
| Modelo | App | Tabela | Notas |
|---|---|---|---|
| `UUIDModel`, `TimeStampedModel`, `BaseModel` (abstractos) | core | — | PK `uuid4`; `created_at`/`updated_at` |
| `TenantOwnedModel` (abstracto) | tenants | — | FK `tenant` com `PROTECT`, não editável |
| `Tenant` | tenants | `tenants_tenant` | `nif` e `slug` únicos na plataforma; NIF normalizado (maiúsculas, sem separadores) |
| `TenantSettings` | tenants | `tenants_tenantsettings` | 1:1 com `Tenant` (PK = `tenant_id`); `CHECK` 0 ≤ IVA ≤ 100 |
| `User` | accounts | `accounts_user` | `AUTH_USER_MODEL`; e-mail em minúsculas + `UNIQUE(lower(email))`; `token_version` |
| `Membership` | accounts | `accounts_membership` | `UNIQUE(tenant, user)`; índice parcial único `user WHERE is_active AND role <> 'CUSTOMER'` |

**Ajustes ao modelo conceptual (decididos na implementação):**
1. `TenantOwnedModel` vive em `apps.tenants`, não em `core`: `core` não pode depender de `tenants` (matriz de dependências, `02` §1).
2. `TenantSettings.default_vat_rate` é **opcional (null)** em vez de ter um valor por omissão: o ADR-0008 proíbe fixar a taxa de IVA no código. A emissão de orçamentos (Fase 3) exigirá que esteja configurada.
3. A tabela `MEMBERSHIP_WORKSHOP` (acesso a oficinas) passa para a app `workshops` (Tarefa 2.3): `accounts` não pode depender de `workshops` (a dependência é no sentido inverso).

### Tarefa 2.3 — 2026-11-18
| Modelo | App | Tabela | Notas |
|---|---|---|---|
| `Workshop` | workshops | `workshops_workshop` | `UNIQUE(tenant, code)`; índice parcial único `tenant WHERE is_headquarters` (uma sede por empresa); código 2–10 `[A-Z0-9]` (prefixo de documentos, ADR-0009) |
| `WorkshopAccess` | workshops | `workshops_workshopaccess` | Substitui `MEMBERSHIP_WORKSHOP` do modelo conceptual; `UNIQUE(membership, workshop)`; `tenant` desnormalizado |

`WorkshopSettings` (preço/hora, IVA por oficina — RF-WSH-05) fica para a Fase 3, quando for usado pelos orçamentos.

### Tarefa 2.4 — 2026-11-18
| Modelo | App | Tabela | Notas |
|---|---|---|---|
| `Plan` | subscriptions | `subscriptions_plan` | `code` único e imutável; limites nulos = ilimitado; `CHECK (monthly_price >= 0)` |
| `Subscription` | subscriptions | `subscriptions_subscription` | 1:1 com `Tenant` (`OneToOne`, PROTECT); estados TRIAL/ACTIVE/PAST_DUE/SUSPENDED/CANCELLED sincronizados com `Tenant.status` pelos services |

### Tarefa 2.5 — 2026-11-18
| Modelo | App | Tabela | Notas |
|---|---|---|---|
| `AuditLog` | core | `core_auditlog` | Só inserção; `tenant_id`/`actor_id` UUID sem FK; índices `(tenant_id, -created_at)` e `(entity_type, entity_id)` |
| `Invitation` | accounts | `accounts_invitation` | Token apenas em SHA-256 (`token_hash` único); índice parcial único `(tenant, email) WHERE pendente`; validade 72 h |

Recuperação de palavra-passe usa o gerador de tokens do Django (sem tabela: token inválido quando a palavra-passe muda; validade `PASSWORD_RESET_TIMEOUT` = 30 min).

### Fase 3 — 3.1 Clientes e 3.2 Veículos — 2026-11-19
| Modelo | App | Tabela | Notas |
|---|---|---|---|
| `Customer` | customers | `customers_customer` | Tipo INDIVIDUAL/COMPANY; telefone em E.164 (`core.phone`); índice parcial único `(tenant, nif) WHERE nif <> ''`; índices em `phone` e `name`; sem DELETE (desactivação) |
| `CustomerContact` | customers | `customers_customercontact` | Contactos adicionais (motorista, gestor de frota) |
| `Vehicle` | vehicles | `vehicles_vehicle` | FK `customer` PROTECT; `UNIQUE(tenant, plate_normalized)`; índice parcial único `(tenant, vin) WHERE vin <> ''`; `current_mileage` só muda por leitura |
| `VehicleOwnership` | vehicles | `vehicles_vehicleownership` | Histórico de proprietários; índice parcial único `vehicle WHERE end_date IS NULL` (um proprietário actual) |
| `MileageReading` | vehicles | `vehicles_mileagereading` | Origem MANUAL/DIAGNOSTIC/ORDER_IN/ORDER_OUT; leitura inferior exige `override_reason` |

**Ajuste ao modelo conceptual:** o catálogo `VehicleMake`/`VehicleModel` fica adiado; marca e modelo são texto livre até haver catálogo (sem impacto nos dados: migração futura por normalização).

### Fase 3 — 3.3 Mecânicos — 2026-11-19
| Modelo | App | Tabela | Notas |
|---|---|---|---|
| `Specialty` | mechanics | `mechanics_specialty` | Único por empresa sem distinguir maiúsculas (`UNIQUE(tenant, lower(name))`); 10 especialidades habituais criadas para cada empresa (sinal em empresas novas, migration `0002` para as existentes) |
| `Mechanic` | mechanics | `mechanics_mechanic` | FK `workshop` PROTECT; `user` opcional (PROTECT); índice parcial único `(tenant, user) WHERE user IS NOT NULL`; `(tenant, employee_code) WHERE employee_code <> ''`; `CHECK hourly_cost >= 0` |
| `MechanicSpecialty` | mechanics | `mechanics_mechanicspecialty` | Nível JUNIOR/PLENO/SENIOR; `UNIQUE(mechanic, specialty)` |
| `WorkSchedule` | mechanics | `mechanics_workschedule` | Vários períodos por dia; `CHECK end_time > start_time`, `CHECK weekday <= 6` (0 = segunda); sobreposição validada no service |
| `Absence` | mechanics | `mechanics_absence` | `CHECK end_at > start_at`; índice `(mechanic, start_at)`; sobreposição validada no service |

### Fase 3 — 3.4 Agendamentos — 2026-11-19
| Modelo | App | Tabela | Notas |
|---|---|---|---|
| `Appointment` | appointments | `appointments_appointment` | FKs PROTECT para oficina, cliente, veículo e responsável (`Mechanic`, opcional); estados de §5.3; `CHECK end_at > start_at`; índices `(tenant, workshop, start_at)` e `(assigned_mechanic, start_at)`; `cancel_reason`, `created_by` |

**Ajuste ao modelo conceptual:** `service_item_id` fica para quando existir o catálogo de serviços (3.6); até lá o serviço é texto (`service`). Sobreposições são **avisos** confirmáveis (RF-APP-04 é "avisar"), não uma restrição da BD.

### Fase 3 — 3.5 Diagnósticos — 2026-11-19
| Modelo | App | Tabela | Notas |
|---|---|---|---|
| `StoredFile` | files | `files_storedfile` | Metadados de ficheiros (ADR-0010): `module`, `path` único (`tenants/<tenant>/<módulo>/<uuid>.<ext>`), `content_type` detectado pelo conteúdo, `size`; conta para `max_storage_mb` |
| `InspectionTemplate` / `InspectionItem` | diagnostics | `diagnostics_inspectiontemplate` / `diagnostics_inspectionitem` | Checklist por empresa ("Inspecção geral", 15 itens, criada por sinal e pela migration `0003` para empresas existentes); itens já usados não se alteram (409 `TEMPLATE_IN_USE`) |
| `Diagnostic` | diagnostics | `diagnostics_diagnostic` | FKs PROTECT para oficina, cliente, veículo, técnico (`Mechanic`), checklist; `appointment` OneToOne (um diagnóstico por agendamento); estados EM_CURSO/CONCLUIDO; índices `(tenant, workshop, -created_at)` e `(vehicle, -created_at)` |
| `DiagnosticSymptom`, `DiagnosticFinding`, `InspectionResult` | diagnostics | — | Listas substituídas em bloco; resultado único por `(diagnostic, item)`; gravidade BAIXA/MEDIA/ALTA/CRITICA; `is_future_recommendation` |
| `DiagnosticPhoto` | diagnostics | `diagnostics_diagnosticphoto` | OneToOne com `StoredFile` (PROTECT); máx. 20 por diagnóstico |

**Ajuste:** `StoredFile` fica na app `files` (e não em `core`, como previa o 03 §6): `core` não pode depender de `tenants` (ADR-0016). A quilometragem de entrada é registada em `MileageReading` (origem DIAGNOSTIC, `source_id` = diagnóstico).

### Fase 3 — 3.6 Orçamentos e ordens de serviço — 2026-11-19
| Modelo | App | Tabela | Notas |
|---|---|---|---|
| `DocumentSequence` | workshops | `workshops_documentsequence` | Contador por oficina × tipo × ano, incrementado com `SELECT … FOR UPDATE` (ADR-0009); `UNIQUE(workshop, doc_type, year)` |
| `ServiceCategory`, `ServiceCatalogItem` | service_orders | — | Catálogo por empresa; código único quando preenchido; `CHECK default_price >= 0` |
| `Quote` / `QuoteItem` | service_orders | — | Número `ORC-<OFICINA>-<ANO>-<NNNNNN>` único por empresa; revisão; decisão (canal, nome, quem registou, motivo); totais `NUMERIC(16,2)`; linhas com snapshot (descrição, preço, desconto, taxa, base, imposto, total) |
| `ServiceOrder` / `ServiceOrderItem` | service_orders | — | Número `<OFICINA>-<ANO>-<NNNNNN>`; estados de §5.1; `diagnostic` OneToOne; linhas só a partir de orçamentos aprovados (`quote_item` OneToOne); km de entrada/saída |
| `ServiceOrderTask` | service_orders | — | Mecânico, estado PENDENTE/EM_CURSO/PAUSADA/CONCLUIDA, `worked_seconds` acumulado + `running_since` (ADR-0006) |
| `ServiceOrderStatusHistory` | service_orders | — | Só inserção: de/para, quem, motivo (RF-SOR-08) |

**Ajustes:** `unit_cost` (custo interno de peça) e as ligações a `part_id` ficam para o inventário (Fase 4). O campo `version` (concorrência optimista) é substituído por bloqueio de linha nas transições (`select_for_update`).
