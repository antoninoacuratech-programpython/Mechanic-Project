import { canOpen, menuFor } from '@/navigation/menu';

// Permissões por perfil exportadas do registo do backend.
import permissions from './role-permissions.json';

const labels = (role: keyof typeof permissions) => menuFor(permissions[role]).map((item) => item.label);

describe('canOpen', () => {
  const open = (role: keyof typeof permissions, path: string) => canOpen(path, permissions[role]);

  it('recusa o endereço de outro perfil, mesmo escrito à mão', () => {
    for (const path of ['/hr', '/audit', '/team', '/company', '/purchases/123', '/low-stock', '/painel/mecanico']) {
      expect(open('RECEPTIONIST', path)).toBe(false);
    }
    for (const path of ['/quotes', '/quotes/123', '/customers', '/caixa', '/atendimento', '/deliveries']) {
      expect(open('MECHANIC', path)).toBe(false);
    }
  });

  it('abre as páginas do próprio perfil e o detalhe', () => {
    for (const path of ['/home', '/account', '/atendimento', '/quotes/123', '/orders/123']) {
      expect(open('RECEPTIONIST', path)).toBe(true);
    }
  });

  it('cada perfil abre exactamente o que tem no menu', () => {
    for (const role of Object.keys(permissions) as (keyof typeof permissions)[]) {
      const visible = menuFor(permissions[role]).map((item) => item.path);
      for (const { path } of menuFor(permissions.ADMIN)) expect(open(role, path)).toBe(visible.includes(path));
    }
  });
});

describe('menuFor', () => {
  it('mostra tudo ao Administrador', () => {
    expect(labels('ADMIN')).toEqual(expect.arrayContaining(['Utilizadores', 'Dados da oficina', 'Orçamentos', 'Estoque baixo']));
  });

  it('o Mecânico não vê orçamentos, clientes nem administração', () => {
    const menu = labels('MECHANIC');
    expect(menu).toEqual(expect.arrayContaining(['Serviços', 'Diagnósticos', 'Produtos e stock']));
    for (const hidden of ['Orçamentos', 'Clientes', 'Utilizadores', 'Dados da oficina', 'Entregar veículo']) {
      expect(menu).not.toContain(hidden);
    }
  });

  it('novo atendimento: Recepção e Direcção; Mecânico, Armazém e Caixa não', () => {
    for (const role of ['RECEPTIONIST', 'MANAGER', 'ADMIN'] as const) {
      expect(labels(role)).toContain('Novo atendimento');
    }
    for (const role of ['MECHANIC', 'WAREHOUSE', 'CASHIER'] as const) {
      expect(labels(role)).not.toContain('Novo atendimento');
    }
  });

  it('o Armazém vê produtos e estoque baixo, mas não atendimento', () => {
    const menu = labels('WAREHOUSE');
    expect(menu).toEqual(expect.arrayContaining(['Produtos e stock', 'Estoque baixo', 'Serviços']));
    for (const hidden of ['Orçamentos', 'Clientes', 'Diagnósticos', 'Agenda']) {
      expect(menu).not.toContain(hidden);
    }
  });

  it('a Caixa consulta clientes, orçamentos e serviços', () => {
    const menu = labels('CASHIER');
    expect(menu).toEqual(expect.arrayContaining(['Clientes', 'Orçamentos', 'Serviços']));
    expect(menu).not.toContain('Diagnósticos');
    expect(menu).not.toContain('Estoque baixo');
  });

  it('pedidos de peças: Mecânico, Chefe e Armazém vêem; Recepção e Caixa não', () => {
    for (const role of ['MECHANIC', 'WORKSHOP_CHIEF', 'WAREHOUSE'] as const) {
      expect(labels(role)).toContain('Pedidos de peças');
    }
    for (const role of ['RECEPTIONIST', 'CASHIER'] as const) {
      expect(labels(role)).not.toContain('Pedidos de peças');
    }
  });

  it('compras e fornecedores: Armazém e Direcção; Recepção, Mecânico e Caixa não', () => {
    for (const role of ['WAREHOUSE', 'MANAGER', 'ADMIN'] as const) {
      expect(labels(role)).toEqual(expect.arrayContaining(['Compras', 'Fornecedores']));
    }
    for (const role of ['RECEPTIONIST', 'MECHANIC', 'CASHIER'] as const) {
      expect(labels(role)).not.toContain('Compras');
    }
  });

  it('a Recepção não tem Caixa, Diagnósticos, Produtos nem Relatórios; os outros perfis mantêm-nos', () => {
    const reception = labels('RECEPTIONIST');
    for (const hidden of ['Caixa', 'Diagnósticos', 'Produtos e stock', 'Relatórios']) expect(reception).not.toContain(hidden);
    for (const role of ['ADMIN', 'MANAGER', 'WORKSHOP_CHIEF', 'MECHANIC', 'WAREHOUSE', 'CASHIER'] as const) {
      expect(labels(role)).toEqual(expect.arrayContaining(['Produtos e stock', 'Relatórios']));
    }
    for (const role of ['ADMIN', 'MANAGER', 'WORKSHOP_CHIEF', 'MECHANIC'] as const) expect(labels(role)).toContain('Diagnósticos');
    // Consulta o diagnóstico a partir da agenda ou da OS, sem abrir a lista.
    expect(canOpen('/diagnostics', permissions.RECEPTIONIST)).toBe(false);
    expect(canOpen('/diagnostics/123', permissions.RECEPTIONIST)).toBe(true);
  });

  it('caixa: Caixa e Direcção; Recepção, Mecânico, Chefe e Armazém não', () => {
    for (const role of ['CASHIER', 'MANAGER', 'ADMIN'] as const) {
      expect(labels(role)).toContain('Caixa');
    }
    for (const role of ['RECEPTIONIST', 'MECHANIC', 'WORKSHOP_CHIEF', 'WAREHOUSE'] as const) {
      expect(labels(role)).not.toContain('Caixa');
    }
  });

  it('relatórios para todos menos a Recepção; RH e auditoria só para a Direcção', () => {
    for (const role of ['ADMIN', 'MANAGER', 'WORKSHOP_CHIEF', 'MECHANIC', 'WAREHOUSE', 'CASHIER'] as const) {
      expect(labels(role)).toContain('Relatórios');
    }
    for (const role of ['ADMIN', 'MANAGER'] as const) {
      expect(labels(role)).toEqual(expect.arrayContaining(['Recursos humanos', 'Auditoria']));
    }
    for (const role of ['RECEPTIONIST', 'WORKSHOP_CHIEF', 'MECHANIC', 'WAREHOUSE', 'CASHIER'] as const) {
      expect(labels(role)).not.toContain('Recursos humanos');
      expect(labels(role)).not.toContain('Auditoria');
    }
  });

  it('o Gerente gere a equipa, mas não os dados da oficina', () => {
    const menu = labels('MANAGER');
    expect(menu).toContain('Utilizadores');
    expect(menu).not.toContain('Dados da oficina');
  });

  it('todos têm o painel e a conta', () => {
    for (const role of Object.keys(permissions) as (keyof typeof permissions)[]) {
      expect(labels(role)).toEqual(expect.arrayContaining(['Painel', 'A minha conta']));
    }
  });
});
