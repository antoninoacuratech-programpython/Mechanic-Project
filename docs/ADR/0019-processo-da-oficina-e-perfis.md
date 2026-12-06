# ADR-0019 — Processo da oficina, sete perfis e matriz de permissões

- **Estado**: Aceite (2026-12-04, pedido do cliente) · **Data**: 2026-12-04 · **Substitui parcialmente**: perfis da migração para oficina única (3 perfis)

## Contexto
O cliente entregou a especificação do processo da oficina (recepção → diagnóstico → orçamento → aprovação → OS → execução → stock → controlo de qualidade → facturação → entrega), uma matriz de permissões por módulo, restrições obrigatórias no backend e fluxos de aprovação (descontos, compra de peças, reparação adicional), e pediu para seguir esse processo em todo o sistema.

Na migração para oficina única o sistema ficou com três perfis (Administrador, Recepcionista, Mecânico). A especificação pede funções separadas para chefe de oficina, armazém, caixa e gerente, com segregação de funções.

## Decisão
1. **Sete perfis** (`accounts.Role`), mantendo os valores existentes:
   - `ADMIN` — Administrador (proprietário): tudo, incluindo dados da oficina e gestão de gerentes/administradores.
   - `MANAGER` — Gerente: gestão total da operação; aprova descontos acima do limite, compras e cancelamentos. Não gere administradores nem gerentes.
   - `RECEPTIONIST` — Recepcionista: recepção do veículo, clientes, veículos, orçamentos, aprovação do cliente e entrega. Consulta diagnósticos sem os alterar.
   - `WORKSHOP_CHIEF` — Chefe de oficina: diagnóstico, distribuição de tarefas, prioridades e prazos, controlo de qualidade.
   - `MECHANIC` — Mecânico: as suas tarefas e diagnósticos; solicita peças. Sem acesso a orçamentos.
   - `WAREHOUSE` — Armazém: produtos, entradas, ajustes, reservas e saídas por OS.
   - `CASHIER` — Caixa: facturação e pagamentos; consulta clientes, orçamentos, OS e stock.
2. **A matriz da especificação vive em `permissions_registry.py`** (uma permissão `<módulo>.<acção>` → perfis). Os endpoints continuam a declarar apenas o código; o frontend monta o menu a partir das permissões da sessão (deixa de haver menus fixos por perfil).
3. **Ajustes de comportamento já nesta etapa**
   - Diagnósticos: Recepção só consulta.
   - Orçamentos: o Mecânico deixa de os ver/criar.
   - Distribuir tarefas (`tasks.manage`): Administrador, Gerente, Chefe.
   - Concluir o controlo de qualidade (`service_orders.quality`): Administrador, Gerente, Chefe — o Mecânico já não fecha a OS.
   - Cancelar e reabrir OS: Administrador e Gerente.
   - Saída de peças por OS (`inventory.issue`): Armazém, Gerente, Administrador. Chefe e Mecânico passam a solicitar (etapa seguinte).
   - Equipa: o Gerente gere utilizadores, mas só o Administrador cria, altera ou desactiva Administradores e Gerentes (`ROLE_NOT_ALLOWED`).
4. **Implementação por etapas** (cada etapa fecha com testes e documentação):
   1. Perfis e matriz de permissões (este ADR).
   2. Recepção: ficha de recepção imprimível, fotografias do estado, validação da recepção (depois de validada não se apaga nem se edita).
   3. Orçamento: limite de desconto por utilizador e pedido de aprovação ao gerente; comprovativo da aprovação do cliente; autorização excepcional documentada para iniciar sem aprovação; orçamento adicional (reparação adicional).
   4. Pedidos e reservas de peças: mecânico solicita → chefe valida → armazém reserva/entrega; sem stock gera pedido de compra.
   5. Compras e fornecedores: pedido (armazém) → aprovação (gerente) → recepção da mercadoria; quem pede não aprova.
   6. Controlo de qualidade: checklist, testes, aprovar/devolver; quem executou não aprova o próprio trabalho.
   7. Facturação e caixa: factura a partir da OS, pagamentos parciais, dívidas, recibos, estorno (nunca eliminação), anulação/rectificação; entrega exige QC aprovado e política de pagamento.
   8. Relatórios por perfil, recursos humanos (salários e comissões com histórico) e ecrã de auditoria.

## Consequências
- Nenhuma migração destrutiva: o campo `role` é texto; os utilizadores existentes mantêm o perfil.
- Etapa 3: o limite de desconto é uma percentagem do valor bruto do orçamento, por utilizador (por omissão 0 %: qualquer desconto da Recepção precisa de aprovação até a Direcção definir o limite). A autorização excepcional não salta a distribuição de tarefas: passa a OS a Aprovada e o Chefe inicia a execução pelo fluxo normal.
- Os testes que assumiam o Mecânico a dar saída de peças ou a fechar o QC passam a usar o perfil responsável.
- Até à etapa 4 o Mecânico não tinha forma de pedir peças no sistema; o Armazém dava a saída na OS.
- Etapa 4: o pedido de peças refere-se sempre a uma linha aprovada da OS (peças fora do orçamento exigem orçamento adicional). A reserva não mexe no stock: é uma quantidade comprometida que as outras saídas respeitam. "Sem stock" fica como estado do pedido até à etapa 5, que o liga ao pedido de compra.
- Etapa 6: a checklist do controlo de qualidade é fixa no backend (uma lista configurável pela oficina fica para depois, se for pedida). A segregação compara o inspector com os mecânicos das tarefas da OS: um Chefe que também executou trabalho nessa OS não a inspecciona.
- Etapa 5: as compras vivem numa app própria (`purchasing`). A segregação abrange quem criou e quem submeteu o pedido; numa oficina com um só director, outro membro da Direcção tem de aprovar. A recepção nunca altera movimentos: cada linha recebida é uma entrada nova, e os pedidos de peças que aguardavam a compra são reservados por ordem de chegada.
- Etapa 7: respeita o âmbito fiscal da v1 (ADR-0011): o documento de cobrança é interno, diz que não é fiscal e guarda o n.º da factura do software certificado; o retrato, a numeração sem saltos e a imutabilidade deixam a porta aberta a integração futura. A política de entrega é "pago ou crédito autorizado pela Direcção", por documento (não há um crédito por cliente configurável). O estorno marca o próprio pagamento (não cria um movimento negativo); o fecho de caixa conta o estorno no dia em que foi feito.
- Etapa 8: a comissão incide sobre a mão-de-obra sem IVA das OS entregues no mês (não sobre peças) e reparte-se pelo tempo registado nas tarefas; sem tempo, em partes iguais. A folha é um cálculo de consulta: o pagamento dos salários continua fora do sistema. A remuneração guarda-se por utilizador (ou por mecânico sem acesso à aplicação) e nunca se edita. Os relatórios lêem dados existentes, sem tabelas próprias.
- "Controlo por oficina" (multi-oficina) continua fora do âmbito: o sistema é de oficina única.
