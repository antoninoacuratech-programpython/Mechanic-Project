# 00 — Visão Geral do Projecto

| Campo | Valor |
|---|---|
| Produto | **SysMach** — Sistema Inteligente de Gestão de Oficinas Mecânicas |
| Tipo | SaaS Multi-Tenant (base de dados partilhada, isolamento lógico por tenant) |
| Plataformas | Web (React Native Web), Android, iOS (Expo) |
| Mercado inicial | Angola |
| Idioma | Português (norma ortográfica usada em Angola) |
| Moeda | Kwanza — Kz (ISO 4217: AOA) |
| Fuso horário inicial | Africa/Luanda (UTC+1, sem horário de Verão) |
| Fase actual | **FASE 0 — Engenharia e Documentação** |
| Estado | Documentação em revisão — aguarda aprovação para FASE 1 |

## 1. Problema

As oficinas mecânicas em Angola gerem a operação maioritariamente em papel, folhas de cálculo e mensagens de WhatsApp. Isto provoca:

- perda do histórico de manutenção dos veículos;
- orçamentos sem rastreabilidade e sem aprovação formal do cliente;
- desconhecimento do stock real de peças e perdas não explicadas;
- dificuldade em medir a produtividade dos mecânicos;
- falta de visão financeira (receita, despesa, lucro, contas a receber);
- clientes sem visibilidade do estado da reparação, gerando chamadas constantes.

## 2. Proposta de valor

O SysMach centraliza todo o ciclo de atendimento — **agendamento → recepção → diagnóstico → orçamento → aprovação → execução → entrega → pagamento** — numa única plataforma, acessível no escritório (Web) e na oficina (mobile), com um portal onde o cliente acompanha o seu veículo.

## 3. Público-alvo e perfis de cliente SaaS

| Segmento | Características | Necessidades-chave |
|---|---|---|
| Oficina pequena | 1 filial, 1–5 mecânicos, dono acumula funções | Simplicidade, mobile, custo baixo |
| Oficina média | 1–2 filiais, recepção dedicada | OS, stock, financeiro, relatórios |
| Grande oficina | Equipas especializadas, chefe de oficina | Produtividade, permissões finas, auditoria |
| Empresa multi-filial | Várias oficinas sob a mesma empresa | Consolidação, transferências de stock, controlo por filial |
| Centro de manutenção | Alto volume, frotas | Agendamento, histórico, clientes empresariais |

## 4. Âmbito

### Dentro do âmbito (versão 1.0)
Multi-tenancy, autenticação e RBAC, oficinas/filiais, clientes, veículos, agendamentos, diagnósticos, orçamentos, ordens de serviço, mecânicos, inventário, fornecedores e compras, financeiro operacional (contas a receber, pagamentos, despesas), dashboard, relatórios, notificações internas, portal do cliente, gestão de planos e assinaturas.

### Fora do âmbito da versão 1.0 (ver riscos R-01 e R-02 em `03_TECHNICAL_ARCHITECTURE.md`)
- Emissão de **facturas fiscais** com validade legal (exige software certificado pela AGT).
- Contabilidade geral (plano de contas, balancetes, IVA declarativo).
- Recursos humanos e processamento salarial.
- Funcionamento totalmente offline (offline-first).
- Integrações de pagamento online (Multicaixa Express, gateways) e envio de SMS/WhatsApp — previstas, dependentes de aprovação de fornecedor.
- Marketplace de peças.

## 5. Mapa de documentos

| Documento | Conteúdo |
|---|---|
| `00_PROJECT_OVERVIEW.md` | Este documento |
| `01_REQUIREMENTS.md` | Requisitos funcionais, não funcionais, casos de uso, critérios de aceitação |
| `02_FUNCTIONAL_ARCHITECTURE.md` | Domínios, módulos, fluxos de negócio, estados, perfis |
| `03_TECHNICAL_ARCHITECTURE.md` | Stack, camadas, multi-tenancy, dependências, riscos |
| `04_DATABASE_DESIGN.md` | Modelo conceptual, diagramas ER, convenções |
| `05_API_DOCUMENTATION.md` | Convenções REST, autenticação, catálogo de recursos planeados |
| `06_SECURITY.md` | Modelo de ameaças, isolamento, RBAC, auditoria |
| `07_UI_UX_GUIDELINES.md` | Identidade visual, tokens, layouts, componentes |
| `08_TESTING_STRATEGY.md` | Pirâmide de testes, testes multi-tenant, cobertura |
| `09_DEPLOYMENT.md` | Ambientes, Docker, Nginx, backups, monitorização |
| `10_DEVELOPMENT_PROGRESS.md` | Estado por fase e por tarefa (fonte de verdade do progresso) |
| `11_CHANGELOG.md` | Histórico de alterações |
| `ADR/` | Registos de decisões arquitecturais |

## 6. Fases

| Fase | Nome | Estado |
|---|---|---|
| 0 | Engenharia e Documentação | Em revisão |
| 1 | Fundação do Projecto | Não iniciada |
| 2 | Multi-tenancy e Autenticação | Não iniciada |
| 3 | Operação da Oficina | Não iniciada |
| 4 | Inventário e Financeiro | Não iniciada |
| 5 | Dashboard e Relatórios | Não iniciada |
| 6 | Mobile e Portal do Cliente | Não iniciada |
| 7 | Testes e Produção | Não iniciada |

## 7. Glossário

| Termo | Significado |
|---|---|
| Tenant / Empresa | Entidade assinante do SaaS. Isola todos os dados. |
| Oficina / Filial | Unidade física de uma empresa. Uma empresa tem 1..N oficinas. |
| OS | Ordem de Serviço. |
| Orçamento | Proposta de serviços e peças, sujeita a aprovação do cliente. |
| Matrícula | Identificação do veículo (ex.: LD-12-34-AB). |
| NIF | Número de Identificação Fiscal. |
| Movimento de stock | Registo imutável de entrada, saída, ajuste ou transferência de peças. |
| Membership | Vínculo entre um utilizador e uma empresa, com um perfil (role). |
| Super Administrador | Operador da plataforma SysMach (não pertence a nenhum tenant). |
