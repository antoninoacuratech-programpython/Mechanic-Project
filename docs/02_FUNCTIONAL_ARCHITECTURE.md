# 02 — Arquitectura Funcional

## 1. Visão de domínios

O sistema organiza-se em **quatro camadas de domínio**. Cada módulo Django pertence a exactamente uma camada. As dependências só podem apontar **para baixo** (ou para o lado, quando explicitamente indicado).

```mermaid
flowchart TB
    subgraph L4["Camada 4 — Análise e Comunicação"]
        reports[reports]
        notifications[notifications]
    end
    subgraph L3["Camada 3 — Operação e Gestão"]
        appointments[appointments]
        diagnostics[diagnostics]
        service_orders[service_orders]
        inventory[inventory]
        suppliers[suppliers]
        finance[finance]
    end
    subgraph L2["Camada 2 — Cadastros Base"]
        workshops[workshops]
        customers[customers]
        vehicles[vehicles]
        mechanics[mechanics]
    end
    subgraph L1["Camada 1 — Plataforma"]
        core[core]
        tenants[tenants]
        accounts[accounts]
        subscriptions[subscriptions]
    end
    L4 --> L3 --> L2 --> L1
```

### Matriz de dependências permitidas

| Módulo | Pode depender de |
|---|---|
| core | — (nenhum módulo de domínio) |
| tenants | core |
| subscriptions | core, tenants |
| accounts | core, tenants, subscriptions (limites do plano — ADR-0016) |
| workshops | core, tenants, subscriptions, accounts (inclui endpoints da própria empresa — ADR-0016) |
| customers | core, tenants, accounts |
| vehicles | core, tenants, accounts, customers |
| mechanics | core, tenants, accounts, workshops |
| files | core, tenants, subscriptions (limite de armazenamento) |
| demo (só dev) | todas — camada mais alta; apenas o comando `seed_demo` |
| appointments | camadas 1–2 |
| diagnostics | camadas 1–2, appointments |
| inventory | camadas 1–2 |
| suppliers | camadas 1–2, inventory |
| service_orders | camadas 1–2, diagnostics, appointments, inventory |
| finance | camadas 1–2, service_orders, suppliers |
| notifications | camadas 1–3 (consome eventos; nenhum módulo importa `notifications` directamente — ver §7) |
| reports | camadas 1–3 (apenas leitura via selectors) |

Regras:
- Proibidas dependências circulares. Uma violação exige ADR.
- Um módulo **lê** dados de outro apenas através de `selectors` desse módulo e **altera** apenas através de `services` desse módulo. Nunca manipula directamente modelos de outro módulo.
- `service_orders → inventory`: a baixa de stock é pedida via `inventory.services.issue_stock(...)`.

### Desvio documentado em relação à especificação
A especificação atribui "tarefas e produtividade" a `mechanics`. Como as tarefas pertencem à execução de uma OS, colocá-las em `mechanics` criaria dependência circular (`mechanics ↔ service_orders`). Decisão:
- `mechanics`: perfil do mecânico, especialidades, disponibilidade, ausências.
- `service_orders`: tarefas da OS (`ServiceOrderTask`) atribuídas a mecânicos.
- `reports`: cálculo de produtividade (lê `service_orders` e `mechanics`).
- A API expõe `GET /api/v1/mechanics/{id}/tasks/` e `/productivity/` para manter a experiência pedida; internamente delega nos selectors correctos. Registado no ADR-0006.

## 2. Responsabilidade detalhada por módulo

| Módulo | Entidades principais | Responsabilidades | Não faz |
|---|---|---|---|
| **core** | Modelos abstractos, `AuditLog`, `StoredFile`, `DocumentSequence` | UUID, timestamps, base multi-tenant, auditoria, ficheiros, numeração, paginação, excepções, utilitários de dinheiro/datas | Regras de negócio de domínio |
| **tenants** | `Tenant`, `TenantSettings` | Ciclo de vida da empresa, contexto de tenant por pedido, configurações globais da empresa | Faturação SaaS |
| **subscriptions** | `Plan`, `Subscription` | Planos, limites, estado comercial, verificação de quotas | Cobrança automática (v1) |
| **accounts** | `User`, `Membership`, `Invitation`, `LoginAttempt` | Autenticação JWT, perfis, RBAC, convites, recuperação de palavra-passe | Dados de mecânicos |
| **workshops** | `Workshop`, `WorkshopSettings` | Filiais, horário, prefixos, parâmetros operacionais | Stock |
| **customers** | `Customer`, `CustomerContact`, `CustomerPortalAccess` | Cadastro, pesquisa, deduplicação, acesso ao portal | Veículos |
| **vehicles** | `VehicleMake`, `VehicleModel`, `Vehicle`, `VehicleOwnership`, `MileageReading` | Veículos, catálogo de marcas/modelos, proprietários, quilometragem | Histórico de OS (lê via selectors de service_orders a partir de reports/portal) |
| **mechanics** | `Mechanic`, `Specialty`, `WorkSchedule`, `Absence` | Perfil técnico, especialidades, disponibilidade | Tarefas, produtividade |
| **appointments** | `Appointment` | Calendário, conflitos, estados, conversão | OS |
| **diagnostics** | `Diagnostic`, `DiagnosticSymptom`, `InspectionTemplate`, `InspectionItem`, `InspectionResult`, `DiagnosticFinding`, `DiagnosticPhoto` | Recepção técnica, checklist, fotos, diagnóstico, recomendações | Preços |
| **service_orders** | `ServiceCategory`, `ServiceCatalogItem`, `Quote`, `QuoteItem`, `ServiceOrder`, `ServiceOrderItem`, `ServiceOrderTask`, `ServiceOrderStatusHistory` | Orçamentos, OS, máquina de estados, tarefas, totais | Pagamentos |
| **inventory** | `PartCategory`, `Part`, `StockLevel`, `StockMovement`, `StockCount`, `Tool` | Peças, stock por oficina, movimentos, alertas, custo médio | Compras |
| **suppliers** | `Supplier`, `SupplierContact`, `SupplierPart`, `PurchaseOrder`, `PurchaseOrderItem`, `GoodsReceipt`, `GoodsReceiptItem` | Fornecedores, encomendas, recepção (→ entrada de stock) | Pagamento a fornecedores (feito em finance) |
| **finance** | `Receivable`, `Payment`, `PaymentAttachment`, `ExpenseCategory`, `Expense`, `ExpenseAttachment` | Contas a receber, pagamentos, despesas, comprovativos | Factura fiscal |
| **notifications** | `Notification`, `NotificationPreference`, `PushDevice`, `EmailOutbox` | Distribuição de eventos por canal | Lógica de negócio |
| **reports** | (sem modelos persistentes além de `ReportExport`) | Indicadores, relatórios, exportações assíncronas, produtividade | Escrita em modelos de outros módulos |

## 3. Perfis e matriz de permissões (RBAC)

Legenda: **C** criar · **L** ler · **A** actualizar · **E** eliminar/desactivar · **—** sem acesso · **(p)** apenas registos próprios · **(o)** apenas oficinas atribuídas.

| Recurso \ Perfil | Super Admin | Proprietário | Administrador | Gerente | Recepcionista | Chefe oficina | Mecânico | Financeiro | Cliente |
|---|---|---|---|---|---|---|---|---|---|
| Empresas (plataforma) | CLAE | — | — | — | — | — | — | — | — |
| Planos | CLAE | L | L | — | — | — | — | — | — |
| Assinatura própria | LA | L | L | — | — | — | — | — | — |
| Dados da empresa | L¹ | LA | LA | L | L | L | L | L | — |
| Oficinas | L¹ | CLAE | CLAE | L(o) | L(o) | L(o) | L(o) | L(o) | — |
| Utilizadores | L¹ | CLAE | CLAE² | L(o) | — | L(o) | — | — | — |
| Clientes | — | CLAE | CLAE | CLAE(o) | CLA | L | L | L | L(p) |
| Veículos | — | CLAE | CLAE | CLAE | CLA | LA | L | L | L(p) |
| Agendamentos | — | CLAE | CLAE | CLAE(o) | CLAE(o) | CLA(o) | L(p) | — | C³ L(p) |
| Diagnósticos | — | CLAE | CLAE | CLAE(o) | CLA(o) | CLAE(o) | CLA(p) | — | L(p)⁴ |
| Catálogo de serviços | — | CLAE | CLAE | CLA | L | L | L | L | — |
| Orçamentos | — | CLAE | CLAE | CLAE(o) | CLA(o) | CLA(o) | L(p) | L(o) | L(p) + aprovar |
| Ordens de serviço | — | CLAE | CLAE | CLAE(o) | CLA(o) | CLAE(o) | L(p) + A estado tarefa | L(o) | L(p) |
| Tarefas da OS | — | CLAE | CLAE | CLAE(o) | L(o) | CLAE(o) | LA(p) | — | — |
| Mecânicos | — | CLAE | CLAE | CLA(o) | L(o) | CLA(o) | L(p) | L(o) | — |
| Peças / stock | — | CLAE | CLAE | CLAE(o) | L(o) | L(o) + requisitar | L(o) + requisitar | L(o) | — |
| Ajustes de stock | — | CLA | CLA | CLA(o) | — | — | — | — | — |
| Fornecedores / compras | — | CLAE | CLAE | CLAE(o) | — | L(o) | — | CLA(o) | — |
| Pagamentos | — | CLA + anular | CLA + anular | CLA(o) | CL(o) | — | — | CLA(o) + anular | L(p) |
| Despesas | — | CLAE | CLAE | CLA(o) | — | — | — | CLAE(o) | — |
| Dashboard | — | L | L | L(o) | L(o) parcial | L(o) operacional | L(p) | L(o) financeiro | — |
| Relatórios / exportações | — | L | L | L(o) | — | L(o) operacional | — | L(o) financeiro | — |
| Auditoria | L | L | L | — | — | — | — | — | — |

Notas: ¹ apenas para suporte, com registo de auditoria obrigatório. ² o Administrador não pode criar nem alterar Proprietários. ³ pedido sujeito a confirmação (Could). ⁴ apenas campos não internos.

Implementação: as permissões são **códigos** (`service_orders.change_status`, `finance.void_payment`, …) mapeados para perfis num único ficheiro no backend (`accounts/permissions_registry.py`). Ver ADR-0005.

## 4. Fluxo principal de negócio

```mermaid
flowchart LR
    A[Agendamento] -->|cliente chega| B[Recepção / Diagnóstico]
    W[Cliente sem marcação] --> B
    B --> C[Orçamento]
    C -->|enviado| D{Cliente aprova?}
    D -->|não| X[Orçamento rejeitado]
    D -->|sim| E[Ordem de Serviço aprovada]
    E --> F[Atribuição de tarefas a mecânicos]
    F --> G[Execução + consumo de peças]
    G -->|trabalho adicional| C
    G --> H[Controlo de qualidade]
    H --> I[OS concluída]
    I --> J[Conta a receber]
    J --> K[Pagamento]
    I --> L[Entrega ao cliente]
    L --> M[Histórico do veículo]
```

## 5. Máquinas de estado

### 5.1 Ordem de Serviço

```mermaid
stateDiagram-v2
    [*] --> ABERTA
    ABERTA --> EM_DIAGNOSTICO
    ABERTA --> AGUARDANDO_APROVACAO
    EM_DIAGNOSTICO --> AGUARDANDO_APROVACAO
    AGUARDANDO_APROVACAO --> APROVADA
    AGUARDANDO_APROVACAO --> CANCELADA
    APROVADA --> EM_EXECUCAO
    EM_EXECUCAO --> AGUARDANDO_PECAS
    AGUARDANDO_PECAS --> EM_EXECUCAO
    EM_EXECUCAO --> AGUARDANDO_APROVACAO: trabalho adicional
    EM_EXECUCAO --> CONTROLO_QUALIDADE
    CONTROLO_QUALIDADE --> EM_EXECUCAO: reprovado
    CONTROLO_QUALIDADE --> CONCLUIDA
    CONCLUIDA --> ENTREGUE
    ABERTA --> CANCELADA
    APROVADA --> CANCELADA
    ENTREGUE --> [*]
    CANCELADA --> [*]
```

| Transição | Perfis autorizados | Regras |
|---|---|---|
| → CANCELADA | Gerente, Chefe, Admin, Proprietário | Motivo obrigatório; repõe stock de peças não aplicadas |
| → APROVADA | Automática via orçamento aprovado, ou Recepcionista+ com registo de canal | Orçamento associado em `APROVADO` |
| → EM_EXECUCAO | Chefe de oficina, Gerente+ | Pelo menos uma tarefa atribuída |
| → CONCLUIDA | Chefe de oficina, Gerente+ | Todas as tarefas concluídas; quilometragem de saída registada |
| → ENTREGUE | Recepcionista+ | Gera/actualiza conta a receber (se ainda não existir) |
| CONCLUIDA/ENTREGUE → reabrir | Gerente+, motivo obrigatório | Auditado |

Correspondência com a interface de referência: "Aberta", "Em Execução", "Aguardando Peças", "Concluída". "Pendentes" no dashboard = `AGUARDANDO_APROVACAO` + `AGUARDANDO_PECAS`.

### 5.2 Orçamento
`RASCUNHO → ENVIADO → APROVADO | REJEITADO | EXPIRADO`; `RASCUNHO`/`ENVIADO` podem ser revistos (nova versão). Um orçamento `APROVADO` é imutável.

### 5.3 Agendamento
`AGENDADO → CONFIRMADO → EM_ATENDIMENTO → CONCLUIDO`; de `AGENDADO`/`CONFIRMADO` para `CANCELADO` ou `NAO_COMPARECEU`.

### 5.4 Encomenda de compra
`RASCUNHO → ENVIADA → PARCIALMENTE_RECEBIDA → RECEBIDA`; `RASCUNHO`/`ENVIADA → CANCELADA`.

### 5.5 Conta a receber
`EM_ABERTO → PARCIALMENTE_PAGA → LIQUIDADA`; `EM_ABERTO → ANULADA` (com motivo). Vencida = atributo calculado (`due_date < hoje` e saldo > 0).

### 5.6 Empresa (tenant)
`EM_TESTE → ACTIVA ↔ SUSPENSA → CANCELADA`.

## 6. Sequência — recepção até pagamento

```mermaid
sequenceDiagram
    actor R as Recepcionista
    actor M as Mecânico
    actor C as Cliente
    participant API as Backend
    participant INV as inventory.services
    participant FIN as finance.services
    R->>API: POST /diagnostics (veículo, km, reclamação)
    M->>API: PATCH /diagnostics/{id} (achados, fotos)
    R->>API: POST /quotes (a partir do diagnóstico)
    R->>API: POST /quotes/{id}/send
    API-->>C: notificação "orçamento disponível"
    C->>API: POST /portal/quotes/{id}/approve
    API->>API: cria/actualiza OS → APROVADA
    M->>API: POST /service-orders/{id}/items (peça)
    API->>INV: issue_stock(peça, qtd, oficina, ref=item)
    INV-->>API: movimento SAIDA
    M->>API: POST /tasks/{id}/complete
    R->>API: POST /service-orders/{id}/transition {ENTREGUE}
    API->>FIN: create_receivable_for_order(os)
    R->>API: POST /payments (valor, método, comprovativo)
```

## 7. Eventos de domínio e notificações

Para evitar dependências de `service_orders`, `inventory`, etc. para `notifications`, os services emitem **eventos de domínio** através de um despachante simples em `core.events` (sinais internos, executados `on_commit`). `notifications` regista os seus receptores. Eventos iniciais:

| Evento | Emissor | Consumidores |
|---|---|---|
| `service_order.status_changed` | service_orders | notifications, reports (cache) |
| `quote.sent`, `quote.approved`, `quote.rejected` | service_orders | notifications |
| `task.assigned` | service_orders | notifications |
| `stock.below_minimum` | inventory | notifications |
| `appointment.reminder_due` | appointments (Celery beat) | notifications |
| `payment.registered` | finance | notifications |
| `subscription.expiring` | subscriptions (Celery beat) | notifications |

## 8. Aplicações cliente (frontend)

Uma única base de código Expo serve três experiências, seleccionadas pelo perfil após autenticação:

| Experiência | Plataformas alvo | Perfis | Navegação |
|---|---|---|---|
| **Backoffice** | Web (principal), tablet | Proprietário, Admin, Gerente, Recepcionista, Financeiro, Chefe | Sidebar (≥ 1024 px), drawer em ecrãs menores |
| **Oficina (mecânico/gestor móvel)** | Android, iOS | Mecânico, Chefe, Gerente | Bottom tabs: Início, Ordens, Notificações, Perfil |
| **Portal do Cliente** | Web e mobile | Cliente | Bottom tabs / top nav simples |
| **Consola da plataforma** | Web | Super Admin | Sidebar própria, área separada |

Estrutura de rotas (Expo Router) proposta:

```
app/
  (auth)/login, forgot-password, reset-password, accept-invite
  (backoffice)/_layout (sidebar)  dashboard, customers, vehicles, appointments,
                                  diagnostics, quotes, service-orders, mechanics,
                                  inventory, suppliers, finance, reports, settings
  (workshop)/_layout (tabs)        home, orders, notifications, profile
  (portal)/_layout                 vehicles, orders, quotes, history, notifications
  (platform)/_layout               tenants, plans, subscriptions
```

A protecção de rotas no frontend é apenas de **experiência**; a autorização efectiva é sempre do backend.
