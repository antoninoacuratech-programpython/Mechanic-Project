# ADR-0018 — Marca SysMach e adopção do design kit

- **Estado**: Aceite (2026-11-25, pedido do cliente) · **Data**: 2026-11-25 · **Fase**: 4

## Contexto
O cliente entregou o `sysmach-design-kit` (GUIA-DE-ESTILO.md, 16 protótipos HTML, ícones da marca) e pediu para melhorar o frontend com essa documentação. Perguntado sobre a marca, escolheu **mudar o produto de MecânicaPro para SysMach** em todo o sistema.

## Decisão
- **Nome**: SysMach em frontend (título, `app.json`, ícones, favicon), backend (e-mails, mensagens, título da API, `DEFAULT_FROM_EMAIL`), README e documentação. O cabeçalho anti-CSRF `X-Requested-With` passa a ter o valor `SysMach` (o backend só verifica a presença).
- **Tokens do guia aplicados literalmente** (`frontend/src/theme/tokens.ts`): marinho `#00264D` (primário), grafite `#1D2935` (sidebar), laranja `#FD8316` (acento e foco), fundo `#E6F4F4`, topbar `#D8E8E7`; Poppins; raios 4/6/12/32; sidebar 280 px, topbar 88 px; ícones Font Awesome 6 solid; 7 badges fixos de estado; moeda `185.400 Kz`.
- **Componentes**: `Button` (maiúsculas 12/600; laranja dentro da topbar), `PageHeader` (topbar com breadcrumb), `SectionCard` (cabeçalho grafite), `DataTable`/`Cell`, `StatusChip` (pill com ponto), `Plate` (matrícula), `BrandLogo`, `AppShell` (sidebar com utilizador, grupos Principal/Cadastros/Gestão e cartão do plano), login do protótipo 01.
- **Acessibilidade mantém prioridade sobre o kit**: o vermelho `#E04848` falha AA como texto, por isso texto de erro usa `#B83232` (`error`) e `#E04848` fica para superfícies (`danger`). Branco sobre laranja só em botões grandes (uso restrito documentado em `tests/theme/contrast.test.ts`). Substitui parcialmente a D-08.

## Dúvidas registadas (o guia manda usar o componente mais próximo)
- Pesquisa global, notificações e "Lembrar-me" do login: não implementados (sem requisito nem backend).
- Registo de período experimental no login: omitido; o acesso continua por convite (o texto do login indica-o).
- KPIs do Painel, Financeiro, Relatórios e Kanban de OS: aguardam as fases respectivas.
- Os e-mails de demonstração mantêm o domínio `mecanicapro.test` (apenas dados locais).

## Consequências
- Ecrãs novos usam estes componentes e tokens; cores fora dos tokens não são permitidas.
- Os ficheiros antigos da marca (`login-oficina.jpg`, `logo-mecanicapro.webp`, `BrandTitle`) foram removidos.
