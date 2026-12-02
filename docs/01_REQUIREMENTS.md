# 01 — Requisitos

Convenções:
- **RF-XXX-NN** — requisito funcional (XXX = módulo).
- **RNF-NN** — requisito não funcional.
- **UC-NN** — caso de uso.
- Prioridade (MoSCoW): **M** = Must, **S** = Should, **C** = Could, **W** = Won't (v1.0).
- Fase = fase de implementação prevista.

---

## 1. Actores

| Código | Actor | Âmbito |
|---|---|---|
| A1 | Super Administrador | Plataforma (sem tenant) |
| A2 | Proprietário da oficina | Empresa inteira |
| A3 | Administrador da oficina | Empresa inteira (sem gestão da assinatura) |
| A4 | Gerente | Uma ou mais oficinas |
| A5 | Recepcionista | Uma ou mais oficinas |
| A6 | Chefe de oficina | Uma ou mais oficinas |
| A7 | Mecânico | Uma oficina |
| A8 | Financeiro | Uma ou mais oficinas |
| A9 | Cliente | Apenas os seus próprios dados (portal) |
| S1 | Sistema (tarefas Celery) | Processos automáticos |

---

## 2. Requisitos funcionais

### 2.1 Plataforma, Tenants e Assinaturas (TEN / SUB)

| ID | Requisito | Prio | Fase |
|---|---|---|---|
| RF-TEN-01 | O Super Administrador cria, suspende e reactiva empresas (tenants). | M | 2 |
| RF-TEN-02 | Cada empresa tem identificador único, razão social, nome comercial, NIF, contactos, moeda, fuso horário e estado (activa, suspensa, cancelada, em teste). | M | 2 |
| RF-TEN-03 | Uma empresa suspensa não pode aceder ao sistema; os dados são preservados. | M | 2 |
| RF-TEN-04 | O Proprietário edita os dados da empresa (excepto estado e plano). | M | 2 |
| RF-SUB-01 | O Super Administrador gere planos (nome, preço mensal em Kz, limites: oficinas, utilizadores, OS/mês, armazenamento). | M | 2 |
| RF-SUB-02 | Cada empresa tem exactamente uma assinatura activa com plano, período e estado. | M | 2 |
| RF-SUB-03 | O sistema impede a criação de recursos que excedam os limites do plano, com mensagem clara. | S | 2 |
| RF-SUB-04 | O sistema notifica o Proprietário antes do fim do período de teste e da renovação. | S | 6 |
| RF-SUB-05 | Cobrança automática da assinatura. | W | — |

### 2.2 Contas, Autenticação e Permissões (ACC)

| ID | Requisito | Prio | Fase |
|---|---|---|---|
| RF-ACC-01 | Autenticação por e-mail e palavra-passe, com emissão de JWT (access + refresh). | M | 2 |
| RF-ACC-02 | Renovação de sessão por refresh token com rotação e revogação. | M | 2 |
| RF-ACC-03 | Terminar sessão invalida o refresh token. | M | 2 |
| RF-ACC-04 | Recuperação de palavra-passe por e-mail com token de uso único e expiração. | M | 2 |
| RF-ACC-05 | O Proprietário/Administrador convida utilizadores, atribui perfil e oficinas permitidas. | M | 2 |
| RF-ACC-06 | Desactivar um utilizador revoga imediatamente as suas sessões. | M | 2 |
| RF-ACC-07 | O utilizador consulta e edita o seu perfil e altera a palavra-passe. | M | 2 |
| RF-ACC-08 | Permissões verificadas no backend em todas as operações (RBAC). | M | 2 |
| RF-ACC-09 | Bloqueio temporário após tentativas de autenticação falhadas consecutivas. | M | 2 |
| RF-ACC-10 | Um cliente com acesso ao portal pode estar associado a várias empresas e escolher qual consultar. | S | 6 |
| RF-ACC-11 | Autenticação por número de telefone + OTP. | C | — |
| RF-ACC-12 | Autenticação de dois factores (2FA) para perfis administrativos. | C | 7 |

### 2.3 Oficinas (WSH)

| ID | Requisito | Prio | Fase |
|---|---|---|---|
| RF-WSH-01 | Criar, editar e desactivar oficinas/filiais de uma empresa. | M | 2 |
| RF-WSH-02 | Cada oficina tem nome, código curto, morada, província, município, telefone, e-mail e horário de funcionamento. | M | 2 |
| RF-WSH-03 | Cada oficina define o prefixo da numeração de documentos (OS, orçamentos). | M | 3 |
| RF-WSH-04 | Utilizadores com âmbito de oficina só vêem dados das oficinas atribuídas. | M | 2 |
| RF-WSH-05 | Configurações operacionais por oficina: taxa de IVA padrão, validade de orçamentos, preço/hora de mão-de-obra. | S | 3 |

### 2.4 Clientes (CUS)

| ID | Requisito | Prio | Fase |
|---|---|---|---|
| RF-CUS-01 | Registar cliente particular ou empresarial (nome, NIF, documento de identificação, telefone, e-mail, morada, observações). | M | 3 |
| RF-CUS-02 | Editar e desactivar clientes (sem eliminação física se existir histórico). | M | 3 |
| RF-CUS-03 | Pesquisar clientes por nome, telefone, NIF ou matrícula de veículo associado. | M | 3 |
| RF-CUS-04 | Registar múltiplos contactos por cliente (ex.: gestor de frota). | S | 3 |
| RF-CUS-05 | Consultar histórico do cliente: veículos, OS, orçamentos, pagamentos, saldo em dívida. | M | 3 |
| RF-CUS-06 | Detectar duplicados por telefone ou NIF na criação, com aviso. | S | 3 |
| RF-CUS-07 | Conceder/revogar acesso do cliente ao portal. | M | 6 |
| RF-CUS-08 | Registar consentimento de comunicação (notificações). | S | 3 |

### 2.5 Veículos (VEH)

| ID | Requisito | Prio | Fase |
|---|---|---|---|
| RF-VEH-01 | Registar veículo: matrícula, marca, modelo, ano, cor, VIN/chassis, quilometragem, combustível, cliente proprietário. | M | 3 |
| RF-VEH-02 | Matrícula única por empresa (normalizada: maiúsculas, sem espaços). | M | 3 |
| RF-VEH-03 | Catálogo de marcas e modelos partilhado pela plataforma, com possibilidade de valor livre quando não existir. | S | 3 |
| RF-VEH-04 | Transferir veículo para outro cliente mantendo histórico de proprietários. | S | 3 |
| RF-VEH-05 | Registar leituras de quilometragem (na recepção e na entrega da OS). | M | 3 |
| RF-VEH-06 | Consultar histórico de manutenção completo do veículo. | M | 3 |
| RF-VEH-07 | Rejeitar leitura de quilometragem inferior à anterior, salvo justificação (ex.: troca de painel). | S | 3 |

### 2.6 Agendamentos (APP)

| ID | Requisito | Prio | Fase |
|---|---|---|---|
| RF-APP-01 | Criar agendamento com oficina, cliente, veículo, tipo de serviço, data/hora início e fim, responsável e observações. | M | 3 |
| RF-APP-02 | Visualizar calendário diário, semanal e mensal, filtrável por oficina e responsável. | M | 3 |
| RF-APP-03 | Estados: Agendado, Confirmado, Em atendimento, Concluído, Cancelado, Não compareceu. | M | 3 |
| RF-APP-04 | Avisar sobreposição de agendamentos para o mesmo responsável. | S | 3 |
| RF-APP-05 | Converter agendamento em diagnóstico ou OS sem redigitar dados. | M | 3 |
| RF-APP-06 | Lembrete ao cliente antes do agendamento. | S | 6 |
| RF-APP-07 | Cliente solicita agendamento pelo portal (sujeito a confirmação). | C | 6 |

### 2.7 Diagnósticos (DIA)

| ID | Requisito | Prio | Fase |
|---|---|---|---|
| RF-DIA-01 | Registar diagnóstico ligado a veículo e cliente (opcionalmente a agendamento) com quilometragem de entrada. | M | 3 |
| RF-DIA-02 | Registar reclamação do cliente e sintomas. | M | 3 |
| RF-DIA-03 | Inspecção por checklist configurável (item → Bom / Atenção / Urgente / N.A.). | S | 3 |
| RF-DIA-04 | Anexar fotografias (câmara no mobile, upload na Web). | M | 3 (Web) / 6 (câmara) |
| RF-DIA-05 | Registar problemas identificados com gravidade e diagnóstico técnico. | M | 3 |
| RF-DIA-06 | Registar recomendações (imediatas e futuras). | M | 3 |
| RF-DIA-07 | Gerar orçamento a partir do diagnóstico. | M | 3/4 |

### 2.8 Orçamentos e Ordens de Serviço (SOR)

| ID | Requisito | Prio | Fase |
|---|---|---|---|
| RF-SOR-01 | Catálogo de serviços (mão-de-obra) por empresa: nome, categoria, preço, tempo estimado. | M | 3 |
| RF-SOR-02 | Criar orçamento com linhas de serviços e peças, descontos e imposto, com total calculado no backend. | M | 3 |
| RF-SOR-03 | Estados do orçamento: Rascunho, Enviado, Aprovado, Rejeitado, Expirado. | M | 3 |
| RF-SOR-04 | Registar aprovação/rejeição do cliente (quem, quando, canal). | M | 3 |
| RF-SOR-05 | Criar OS com número único sequencial por oficina e ano (ex.: `LDA-2026-000123`). | M | 3 |
| RF-SOR-06 | OS liga cliente, veículo, diagnóstico (opcional), orçamento (opcional), serviços, peças, mecânicos, prazo prometido. | M | 3 |
| RF-SOR-07 | Ciclo de estados da OS conforme `02_FUNCTIONAL_ARCHITECTURE.md` §5, com transições validadas no backend. | M | 3 |
| RF-SOR-08 | Histórico de alterações de estado (quem, quando, de/para, motivo). | M | 3 |
| RF-SOR-09 | Dividir OS em tarefas atribuídas a mecânicos, com início, fim e tempo gasto. | M | 3 |
| RF-SOR-10 | Adicionar peças à OS com reserva/baixa de stock. | M | 4 |
| RF-SOR-11 | Trabalhos adicionais descobertos durante a execução exigem nova aprovação do cliente. | S | 3 |
| RF-SOR-12 | Imprimir/exportar OS e orçamento em PDF. | S | 5 |
| RF-SOR-13 | Valores da OS ficam congelados (snapshot de preços) após aprovação. | M | 3 |

### 2.9 Mecânicos (MEC)

| ID | Requisito | Prio | Fase |
|---|---|---|---|
| RF-MEC-01 | Perfil de mecânico associado a utilizador (opcional) e a oficina. | M | 3 |
| RF-MEC-02 | Especialidades (motor, electricidade, travões, suspensão, chaparia, pintura, ar condicionado, diagnóstico electrónico…). | M | 3 |
| RF-MEC-03 | Disponibilidade: horário semanal e ausências. | S | 3 |
| RF-MEC-04 | Lista de tarefas atribuídas ao mecânico (vista mobile). | M | 3 (API) / 6 (app) |
| RF-MEC-05 | Indicadores de produtividade: OS concluídas, horas registadas, horas faturáveis, retrabalho. | S | 5 |
| RF-MEC-06 | Histórico de trabalhos do mecânico. | M | 3 |

### 2.10 Inventário (INV)

| ID | Requisito | Prio | Fase |
|---|---|---|---|
| RF-INV-01 | Registar peças: código interno (SKU), referência do fabricante, nome, marca, categoria, unidade, preço de custo, preço de venda, stock mínimo. | M | 4 |
| RF-INV-02 | Stock mantido por oficina. | M | 4 |
| RF-INV-03 | Movimentos: Entrada (compra), Saída (OS), Ajuste (+/–, com motivo), Transferência entre oficinas, Devolução. | M | 4 |
| RF-INV-04 | Movimentos são imutáveis; correcções fazem-se com movimento inverso. | M | 4 |
| RF-INV-05 | Stock nunca fica negativo, salvo configuração explícita da empresa. | M | 4 |
| RF-INV-06 | Alertas de stock abaixo do mínimo. | M | 4 |
| RF-INV-07 | Histórico de movimentos por peça, oficina e período. | M | 4 |
| RF-INV-08 | Custo médio ponderado actualizado nas entradas. | S | 4 |
| RF-INV-09 | Registo de ferramentas e equipamentos (código, estado, localização). | C | 4 |
| RF-INV-10 | Inventário físico (contagem) com geração de ajustes. | S | 4 |

### 2.11 Fornecedores e Compras (SUP)

| ID | Requisito | Prio | Fase |
|---|---|---|---|
| RF-SUP-01 | Registar fornecedores (nome, NIF, contactos, condições de pagamento). | M | 4 |
| RF-SUP-02 | Associar peças a fornecedores com referência e último preço. | S | 4 |
| RF-SUP-03 | Criar encomendas de compra com linhas e estados (Rascunho, Enviada, Parcialmente recebida, Recebida, Cancelada). | M | 4 |
| RF-SUP-04 | Recepção (total ou parcial) gera movimentos de entrada de stock. | M | 4 |
| RF-SUP-05 | Recepção pode gerar despesa/conta a pagar no financeiro. | S | 4 |

### 2.12 Financeiro (FIN)

| ID | Requisito | Prio | Fase |
|---|---|---|---|
| RF-FIN-01 | Gerar conta a receber a partir de OS concluída. | M | 4 |
| RF-FIN-02 | Registar pagamentos (total ou parcial) com método: Numerário, TPA/Multicaixa, Transferência, Multicaixa Express, Outro. | M | 4 |
| RF-FIN-03 | Anexar comprovativos a pagamentos e despesas. | M | 4 |
| RF-FIN-04 | Registar despesas por categoria, oficina, fornecedor (opcional) e data. | M | 4 |
| RF-FIN-05 | Contas a receber com saldo, vencimento e antiguidade (aging). | M | 4 |
| RF-FIN-06 | Anular pagamento apenas por perfil autorizado, com motivo e auditoria (sem eliminar). | M | 4 |
| RF-FIN-07 | Emitir recibo interno de pagamento (não fiscal) em PDF. | S | 5 |
| RF-FIN-08 | Emissão de factura fiscal certificada AGT. | W | — (ver ADR-0011) |
| RF-FIN-09 | Fecho de caixa diário por oficina. | C | 5 |

### 2.13 Dashboard (DSH)

| ID | Requisito | Prio | Fase |
|---|---|---|---|
| RF-DSH-01 | Indicadores: total de serviços, OS abertas, em execução, concluídas, receita, despesas, lucro, mecânicos activos. | M | 5 |
| RF-DSH-02 | Serviços mais solicitados e evolução financeira (gráficos). | M | 5 |
| RF-DSH-03 | Filtro por período (hoje, 7 dias, 30 dias, mês, intervalo) e por oficina. | M | 5 |
| RF-DSH-04 | Indicadores calculados exclusivamente pelo backend a partir de dados reais. | M | 5 |
| RF-DSH-05 | Variação percentual face ao período anterior. | S | 5 |
| RF-DSH-06 | Dashboard adaptado ao perfil (ex.: mecânico vê as suas tarefas). | S | 5/6 |

### 2.14 Relatórios (REP)

| ID | Requisito | Prio | Fase |
|---|---|---|---|
| RF-REP-01 | Serviços realizados por período, oficina, tipo. | M | 5 |
| RF-REP-02 | Receitas e despesas por período; rentabilidade (receita – custo de peças – despesas). | M | 5 |
| RF-REP-03 | Produtividade dos mecânicos. | M | 5 |
| RF-REP-04 | Consumo de peças e valorização de stock. | M | 5 |
| RF-REP-05 | Clientes recorrentes e clientes inactivos. | S | 5 |
| RF-REP-06 | Exportar relatórios em CSV/XLSX e PDF (processamento assíncrono para volumes grandes). | M | 5 |
| RF-REP-07 | Consulta do registo de auditoria por perfis autorizados. | M | 5 |

### 2.15 Notificações (NOT)

| ID | Requisito | Prio | Fase |
|---|---|---|---|
| RF-NOT-01 | Notificações internas (in-app) com estado lido/não lido. | M | 6 |
| RF-NOT-02 | Eventos: OS mudou de estado, orçamento aguarda aprovação, stock mínimo, agendamento próximo, tarefa atribuída. | M | 6 |
| RF-NOT-03 | Notificações por e-mail. | M | 6 |
| RF-NOT-04 | Notificações push mobile. | S | 6 |
| RF-NOT-05 | SMS/WhatsApp (dependente de fornecedor aprovado). | C | — |
| RF-NOT-06 | Preferências de notificação por utilizador. | S | 6 |

### 2.16 Portal do Cliente (POR)

| ID | Requisito | Prio | Fase |
|---|---|---|---|
| RF-POR-01 | Cliente consulta os seus veículos. | M | 6 |
| RF-POR-02 | Cliente acompanha estado das OS em curso. | M | 6 |
| RF-POR-03 | Cliente consulta e aprova/rejeita orçamentos. | M | 6 |
| RF-POR-04 | Cliente consulta histórico de serviços e pagamentos. | M | 6 |
| RF-POR-05 | Cliente recebe notificações. | M | 6 |
| RF-POR-06 | Cliente nunca vê custos internos, margens, notas internas nem dados de outros clientes. | M | 6 |

### 2.17 Auditoria (AUD)

| ID | Requisito | Prio | Fase |
|---|---|---|---|
| RF-AUD-01 | Registar operações críticas: autenticação, gestão de utilizadores e permissões, mudanças de estado de OS e orçamentos, movimentos de stock, pagamentos, anulações, exportações, acessos do Super Administrador a dados de tenants. | M | 2 (base) / 5 (consulta) |
| RF-AUD-02 | Registo contém: tenant, utilizador, acção, entidade, identificador, valores antes/depois (campos relevantes), IP, user-agent, data/hora. | M | 2 |
| RF-AUD-03 | Registo de auditoria é apenas de inserção (sem edição nem eliminação pela aplicação). | M | 2 |

---

## 3. Requisitos não funcionais

| ID | Categoria | Requisito | Métrica / critério |
|---|---|---|---|
| RNF-01 | Segurança | Isolamento total de dados entre tenants | 0 acessos cruzados na suite de testes de isolamento (todos os endpoints) |
| RNF-02 | Segurança | Autorização exclusivamente validada no backend | Cada endpoint tem teste de permissão negada |
| RNF-03 | Segurança | Palavras-passe com hash Argon2 (ou PBKDF2 padrão Django) | Configurado em `PASSWORD_HASHERS` |
| RNF-04 | Segurança | Comunicação apenas por HTTPS em produção; HSTS | Verificação em deploy |
| RNF-05 | Segurança | Segredos apenas em variáveis de ambiente | Nenhum segredo no repositório (verificação em CI) |
| RNF-06 | Desempenho | Listagens paginadas respondem em < 500 ms (p95) com 100 000 registos por tenant | Teste de carga Fase 7 |
| RNF-07 | Desempenho | Dashboard responde em < 1,5 s (p95) | Teste de carga Fase 7 |
| RNF-08 | Desempenho | Sem queries N+1 nas listagens | Testes com `assertNumQueries` |
| RNF-09 | Escalabilidade | Backend stateless, escalável horizontalmente | Sessão apenas em JWT/Redis |
| RNF-10 | Disponibilidade | 99,5 % mensal em produção | Monitorização |
| RNF-11 | Resiliência | Backups diários da base de dados com retenção ≥ 30 dias e teste de restauro mensal | Procedimento em `09_DEPLOYMENT.md` |
| RNF-12 | Rede | Uso eficiente de dados móveis: imagens comprimidas no cliente antes do upload (≤ 1600 px, JPEG ~0,7), respostas paginadas | Verificação Fase 6 |
| RNF-13 | Rede | A aplicação tolera falhas de rede com mensagens claras e nova tentativa | Testes manuais em rede lenta |
| RNF-14 | Usabilidade | Interface em português, formato de data `dd/mm/aaaa`, moeda `Kz 1.234.567,00` | Revisão UI |
| RNF-15 | Usabilidade | Web responsiva de 360 px a 1920 px | Revisão UI |
| RNF-16 | Acessibilidade | Contraste mínimo WCAG 2.1 AA para texto | Ver `07_UI_UX_GUIDELINES.md` |
| RNF-17 | Manutenibilidade | Cobertura de testes backend ≥ 85 % nos módulos `services`/`selectors`/`permissions` | Relatório de cobertura |
| RNF-18 | Manutenibilidade | Lint e formatação automáticos (backend e frontend) | CI |
| RNF-19 | Documentação | Todos os endpoints documentados em OpenAPI | Schema gerado sem avisos |
| RNF-20 | Rastreabilidade | Operações críticas auditadas | RF-AUD-01 |
| RNF-21 | Conformidade | Tratamento de dados pessoais conforme legislação angolana de protecção de dados (a validar juridicamente) | Ver `06_SECURITY.md` §9 |
| RNF-22 | Integridade | Operações financeiras e de stock em transacções atómicas | Testes de concorrência |
| RNF-23 | Precisão | Valores monetários em decimal (nunca vírgula flutuante), 2 casas decimais | Revisão de código |
| RNF-24 | Tempo | Datas armazenadas em UTC, apresentadas no fuso do tenant | Testes |
| RNF-25 | Portabilidade | Execução completa via Docker Compose | `docker compose up` funcional |
| RNF-26 | Observabilidade | Logs estruturados (JSON) com `request_id` e `tenant_id` | Fase 7 |

---

## 4. Casos de uso principais

| ID | Caso de uso | Actor principal | Módulos |
|---|---|---|---|
| UC-01 | Registar nova empresa (onboarding) | A1 | tenants, subscriptions, accounts, workshops |
| UC-02 | Autenticar-se | Todos | accounts |
| UC-03 | Convidar utilizador e atribuir perfil | A2, A3 | accounts |
| UC-04 | Registar cliente e veículo | A5 | customers, vehicles |
| UC-05 | Agendar serviço | A5 | appointments |
| UC-06 | Receber veículo e diagnosticar | A5, A6, A7 | diagnostics |
| UC-07 | Elaborar e enviar orçamento | A5, A6 | service_orders |
| UC-08 | Aprovar orçamento | A9 (ou A5 em nome do cliente) | service_orders |
| UC-09 | Abrir e atribuir OS | A6 | service_orders, mechanics |
| UC-10 | Executar tarefa e registar tempo | A7 | service_orders |
| UC-11 | Requisitar peça para OS | A7, A6 | inventory, service_orders |
| UC-12 | Concluir e entregar veículo | A6, A5 | service_orders, vehicles |
| UC-13 | Registar pagamento | A8, A5 | finance |
| UC-14 | Registar despesa | A8 | finance |
| UC-15 | Encomendar e receber peças | A4, A8 | suppliers, inventory |
| UC-16 | Consultar dashboard | A2, A3, A4 | reports |
| UC-17 | Exportar relatório | A2, A3, A4, A8 | reports |
| UC-18 | Acompanhar reparação | A9 | portal (customers, service_orders) |
| UC-19 | Suspender empresa por falta de pagamento | A1 | tenants, subscriptions |

### Descrição detalhada — exemplos críticos

**UC-08 — Aprovar orçamento**
- Pré-condição: orçamento em estado `ENVIADO`, não expirado.
- Fluxo principal: (1) cliente abre orçamento no portal; (2) revê linhas e total; (3) aprova; (4) sistema regista aprovação (utilizador, data/hora, canal = portal, IP); (5) sistema congela preços; (6) se existir OS associada em `AGUARDANDO_APROVACAO`, transita para `APROVADA`; (7) notifica recepção e chefe de oficina.
- Alternativos: 3a — cliente rejeita com motivo → estado `REJEITADO`; 3b — recepcionista regista aprovação recebida por telefone → canal = telefone, utilizador = recepcionista.
- Excepções: orçamento expirado → erro `QUOTE_EXPIRED`; orçamento de outro cliente → `404`.

**UC-11 — Requisitar peça para OS**
- Pré-condição: OS em `APROVADA` ou `EM_EXECUCAO`; peça activa.
- Fluxo: (1) mecânico/chefe adiciona peça e quantidade à OS; (2) backend, numa transacção com bloqueio de linha (`SELECT … FOR UPDATE`) sobre o nível de stock, valida quantidade disponível; (3) cria movimento `SAIDA` ligado à linha da OS; (4) actualiza stock; (5) se stock < mínimo, emite alerta.
- Excepções: stock insuficiente → `409 INSUFFICIENT_STOCK`; OS noutro estado → `409 INVALID_STATE`.

**UC-13 — Registar pagamento**
- Pré-condição: conta a receber com saldo > 0.
- Fluxo: (1) financeiro indica valor, método, data, referência e comprovativo; (2) backend valida valor ≤ saldo; (3) cria pagamento e actualiza saldo atomicamente; (4) audita; (5) se saldo = 0, conta passa a `LIQUIDADA`.

---

## 5. Critérios de aceitação

### 5.1 Critérios globais (Definition of Done — aplicável a todas as tarefas)
1. Código implementado segundo a arquitectura (`services`/`selectors`/`permissions`).
2. Todos os endpoints novos documentados no OpenAPI, com exemplos.
3. Testes automáticos: sucesso, validação, permissão negada, **isolamento entre tenants**.
4. Sem queries N+1 nas listagens (verificado com teste).
5. Lint e formatação sem erros.
6. Ecrãs com estados de carregamento, vazio e erro.
7. `docs/10_DEVELOPMENT_PROGRESS.md` e `docs/11_CHANGELOG.md` actualizados.
8. Relatório final no formato da secção 14 da especificação.

### 5.2 Critérios por módulo (amostra verificável — formato Dado/Quando/Então)

**Multi-tenancy**
- Dado um utilizador da Empresa A, quando pede `GET /api/v1/customers/{uuid}` de um cliente da Empresa B, então recebe `404` (não `403`, para não revelar existência).
- Dado um utilizador da Empresa A, quando envia `tenant` ou `tenant_id` no corpo de um `POST`, então o campo é ignorado e o registo pertence à Empresa A.
- Dado um utilizador da Empresa A, quando cria uma OS referenciando o UUID de um veículo da Empresa B, então recebe `400` com erro de validação no campo `vehicle`.

**Autenticação**
- Dado um access token expirado, quando faz um pedido, então recebe `401` com código `token_not_valid`.
- Dado um refresh token já usado (rotação), quando é reutilizado, então recebe `401`.
- Dadas 5 tentativas falhadas em 15 minutos, então a 6.ª é bloqueada com `429`.

**Ordens de serviço**
- Dada uma OS `CONCLUIDA`, quando se tenta passar para `EM_EXECUCAO` sem perfil de chefe de oficina e sem motivo, então `409 INVALID_TRANSITION`.
- Dadas duas OS criadas em simultâneo na mesma oficina, então recebem números consecutivos e distintos.
- Dado um orçamento aprovado, quando o preço do catálogo muda, então o total da OS não se altera.

**Inventário**
- Dado stock = 2, quando dois pedidos simultâneos retiram 2 unidades cada, então apenas um sucede e o outro recebe `409 INSUFFICIENT_STOCK`.
- O stock calculado pela soma dos movimentos é sempre igual ao stock registado (teste de consistência).

**Financeiro**
- Um pagamento superior ao saldo é rejeitado com `400`.
- Um pagamento anulado mantém-se no histórico com estado `ANULADO` e motivo, e o saldo é reposto.

**Portal do cliente**
- Um cliente nunca recebe os campos `cost_price`, `margin`, `internal_notes`.
- Um cliente só lista OS dos veículos de que é proprietário.

**Dashboard**
- Os valores apresentados coincidem com os obtidos pelos relatórios para o mesmo período e oficina.
