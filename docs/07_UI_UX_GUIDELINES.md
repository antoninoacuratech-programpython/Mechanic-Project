# 07 — Directrizes de UI/UX

> **Desde 2026-11-25 (ADR-0018) a referência visual é o `sysmach-design-kit` (GUIA-DE-ESTILO.md).** Os tokens em vigor estão em `frontend/src/theme/tokens.ts`; as tabelas de cores abaixo são históricas (marca MecânicaPro) e mantêm-se só pelas regras de acessibilidade.

Referências visuais aprovadas pelo cliente (raiz do projecto):
- `MecânicaPro Workshop Management Dashboard.png` — dashboard Web, app mobile, listagens, agenda, relatórios, login.
- `MecânicaPro_ Precision in Motion.png` — imagem de marca (oficina, uniforme, logótipo).

> Recomenda-se mover estas imagens para `docs/assets/` na Fase 1.

## 1. Princípios
1. **Profissional e sóbrio** — produto SaaS empresarial; sem decoração gratuita, sem emojis como ícones.
2. **Tarefa primeiro** — cada ecrã responde a "o que o utilizador precisa de fazer agora".
3. **Consistência** — os mesmos componentes, cores de estado e padrões em toda a aplicação.
4. **Resiliência visível** — estados de carregamento, vazio, erro e sem rede em todos os ecrãs com dados.
5. **Uso na oficina** — no mobile, alvos de toque ≥ 48 px, texto legível com luvas/ecrã sujo, poucas digitações.

## 2. Cores (tokens)

| Token | Hex | Uso |
|---|---|---|
| `color.navy.900` | `#101E2D` | Sidebar, cabeçalho mobile, texto sobre laranja |
| `color.navy.700` | `#1D344A` | Superfícies secundárias escuras, hover da sidebar |
| `color.orange.500` | `#FF852D` | Acento: item activo, botão primário, destaques |
| `color.orange.700` | `#B4530A` | Texto/ícones laranja sobre fundo claro (≈ 5,0:1). O valor proposto na Fase 0 (`#C25A0E`) dava 4,4:1 e falhava AA — corrigido na Fase 1, verificado por teste automático (`frontend/tests/theme/contrast.test.ts`) |
| `color.white` | `#FFFFFF` | Cartões, superfícies |
| `color.bg` | `#F3F5F7` | Fundo da aplicação |
| `color.text` | `#172333` | Texto principal |
| `color.text.muted` | `#5B6B7C` *(proposto)* | Texto secundário |
| `color.border` | `#DDE3E9` *(proposto)* | Divisores e contornos |

### Cores de estado (propostas, derivadas da referência)

| Estado | Fundo | Texto | Uso |
|---|---|---|---|
| Informação / Aberta | `#E6F0FB` | `#1A5FB4` | OS aberta, agendado |
| Em execução | `#FFF1E6` | `#B4530A` | OS em execução |
| Sucesso / Concluída | `#E7F6EC` | `#1E7B3A` | Concluída, pago, stock OK |
| Atenção / Aguardando | `#FFF7DB` | `#8A6100` | Aguardando peças/aprovação, stock baixo |
| Erro / Cancelada | `#FDECEC` | `#B42318` | Cancelada, falha, stock esgotado |

### ⚠ Acessibilidade da cor laranja
- Branco sobre `#FF852D` tem contraste **≈ 2,4:1** — falha WCAG AA (4,5:1 texto normal; 3:1 texto grande).
- `#101E2D` sobre `#FF852D` tem contraste **≈ 6,5:1** — passa AA.
- **Regra (aprovada em 2026-11-18, D-08)**: botões primários laranja usam sempre texto `navy.900`, nunca branco (ao contrário da imagem de referência).
- Texto laranja sobre fundo claro usa `orange.700`.

## 3. Tipografia
- Família: **Inter** (carregada via `expo-font`, licença SIL OFL) — legível em ecrã, ampla cobertura de acentos. Alternativa: fonte do sistema.
- Escala: 12 (legenda) · 14 (corpo) · 16 (corpo mobile / input) · 18 (subtítulo) · 22 (título de secção) · 28 (título de página) · 32 (valor de KPI).
- Números tabulares (`fontVariant: ['tabular-nums']`) em tabelas e valores monetários.

## 4. Espaçamento, raio, elevação
- Grelha de 4 px: `4, 8, 12, 16, 24, 32, 48`.
- Raio: 8 px (inputs, botões), 12 px (cartões), 16 px (tiles mobile).
- Elevação mínima: cartões com sombra suave ou contorno `border`; sem sombras pesadas.

## 5. Layouts

| Breakpoint | Largura | Navegação | Conteúdo |
|---|---|---|---|
| `sm` | < 768 | Bottom tabs (oficina/portal) ou drawer (backoffice) | 1 coluna, listas em cartões |
| `md` | 768–1023 | Drawer recolhível | 2 colunas, tabelas simplificadas |
| `lg` | ≥ 1024 | Sidebar fixa 240 px (`navy.900`), item activo em laranja | Grelha de 12 colunas, tabelas completas |

Cabeçalho Web: título da página + subtítulo, selector de período/oficina à direita, notificações e menu do utilizador.

## 6. Componentes base (`src/components`)

| Componente | Descrição |
|---|---|
| `AppShell` | Sidebar / drawer / tabs conforme breakpoint e experiência |
| `PageHeader` | Título, subtítulo, acções primárias |
| `StatCard` | Ícone, valor, rótulo, variação % (cor por sinal) |
| `DataTable` | Tabela responsiva: ordenação, paginação, acções por linha; em `sm` vira lista de cartões |
| `SearchInput` | Pesquisa com debounce |
| `StatusChip` | Estado com cor de estado e texto (nunca só cor) |
| `MoneyText` | Formata `Kz 1.234.567,00` |
| `FormField` (+ variantes) | Integração React Hook Form + mensagens de erro |
| `EmptyState`, `ErrorState`, `LoadingState`, `OfflineBanner` | Estados obrigatórios |
| `ConfirmDialog` | Confirmação de acções destrutivas, com motivo quando exigido |
| `PhotoPicker` | Câmara/galeria com compressão |
| `Calendar` | Vistas dia/semana/mês para agendamentos |

Ícones: um único conjunto — **Material Community Icons** (incluído no ecossistema Expo/Paper).

## 7. Formatação (pt-AO)

| Tipo | Formato | Exemplo |
|---|---|---|
| Moeda | `Kz` + separador de milhares `.` e decimal `,` | `Kz 3.245.000,00` (KPIs podem omitir decimais) |
| Data | `dd/mm/aaaa` | `18/11/2026` |
| Hora | 24 h | `14:30` |
| Telefone | `+244 9XX XXX XXX` | `+244 923 456 789` |
| Matrícula | Maiúsculas com hífens | `LD-12-34-AB` |
| Números de documento | Prefixo da oficina | `LDA-2026-000123` |

## 8. Padrões de interacção
- Acções destrutivas: confirmação explícita; preferir "Desactivar" a "Eliminar".
- Formulários longos (OS, orçamento) em secções; botão guardar fixo no rodapé no mobile.
- Validação: inline após sair do campo; erros do backend mapeados para os campos.
- Feedback: toast para sucesso; mensagens de erro em português claro, sem jargão técnico, com acção sugerida.
- Listas: pesquisa sempre visível; filtros em painel/sheet; contagem "Mostrando 1–20 de 245".
- Mobile do mecânico: ecrã inicial = tarefas de hoje; acções Iniciar / Pausar / Concluir com um toque; foto em ≤ 2 toques.

## 9. Acessibilidade
- Contraste AA (ver §2).
- `accessibilityLabel` em ícones e botões só com ícone.
- Estado nunca comunicado apenas por cor.
- Suporte a escala de fonte do sistema no mobile até 130 % sem quebra de layout.
- Navegação por teclado e foco visível na Web.

## 10. Correcções face à imagem de referência
| Observação | Correcção |
|---|---|
| Preços em `R$` no ecrã de stock | Usar `Kz` |
| Texto branco em botões laranja | Texto `navy.900` (contraste) |
| "Configuracções" na sidebar | "Configurações" |
| Estado "Pendentes" sem definição | = Aguardando aprovação + Aguardando peças |
