import { changePasswordSchema, loginSchema } from '@/features/auth/schemas';
import { homeFor } from '@/navigation/destination';
import type { Session } from '@/types/api';
import { formatDate, formatKz, formatLimit, formatQty } from '@/utils/format';

describe('formatação pt-AO', () => {
  it.each([
    ['1234567.5', '1.234.567,50 Kz'],
    [15000, '15.000 Kz'],
    ['185400.00', '185.400 Kz'],
    ['0', '0 Kz'],
    [-250.4, '-250,40 Kz'],
    [null, '—'],
    ['abc', '—'],
  ])('formatKz(%p) = %p', (input, expected) => {
    expect(formatKz(input as string | number | null)).toBe(expected);
  });

  it('formata datas sem fuso como dd/mm/aaaa', () => {
    expect(formatDate('2026-11-19')).toBe('19/11/2026');
    expect(formatDate(null)).toBe('—');
  });

  it('mostra limites ilimitados', () => {
    expect(formatLimit(3, null)).toBe('3 (ilimitado)');
    expect(formatLimit(1, 2)).toBe('1 de 2');
  });
});

function session(overrides: Partial<Session> = {}): Session {
  return {
    user: { id: '1', email: 'a@x.ao', first_name: 'A', last_name: '', full_name: 'A', is_platform_admin: false },
    active_membership: {
      id: 'm',
      role: 'OWNER',
      role_label: 'Proprietário',
      all_workshops: true,
      available: true,
      tenant: { id: 't', trade_name: 'Auto', slug: 'auto', status: 'ACTIVA' },
    },
    memberships: [],
    requires_tenant_selection: false,
    permissions: [],
    ...overrides,
  };
}

describe('quantidades de stock', () => {
  it.each([
    ['12.000', undefined, '12'],
    ['2.500', 'L', '2,5 L'],
    ['1250.125', 'KG', '1.250,125 KG'],
    ['-3.000', 'UN', '-3'],
    [null, undefined, '—'],
  ])('formatQty(%p, %p) = %p', (input, unit, expected) => {
    expect(formatQty(input as string | null, unit as string | undefined)).toBe(expected);
  });
});

describe('encaminhamento por estado de sessão', () => {
  it('aguarda enquanto a sessão carrega', () => {
    expect(homeFor('loading', null)).toBeNull();
  });

  it('sem sessão vai para o login', () => {
    expect(homeFor('signedOut', null)).toBe('/login');
  });

  it('Super Administrador vai para a consola da plataforma', () => {
    const admin = session({
      user: { ...session().user, is_platform_admin: true },
      active_membership: null,
    });
    expect(homeFor('signedIn', admin)).toBe('/platform/tenants');
  });

  it('várias empresas sem escolha vai para a selecção', () => {
    expect(homeFor('signedIn', session({ requires_tenant_selection: true, active_membership: null }))).toBe(
      '/select-tenant',
    );
  });

  it('com empresa activa vai para o início', () => {
    expect(homeFor('signedIn', session())).toBe('/home');
  });
});

describe('validação de formulários', () => {
  it('login exige e-mail válido e palavra-passe', () => {
    expect(loginSchema.safeParse({ email: 'x', password: '' }).success).toBe(false);
    expect(loginSchema.safeParse({ email: 'a@b.ao', password: 'x' }).success).toBe(true);
  });

  it('confirmação tem de coincidir e o erro vai para o campo de confirmação', () => {
    const result = changePasswordSchema.safeParse({
      current_password: 'actual',
      new_password: 'Nova-Senha-2026',
      confirm_password: 'Outra-Senha-2026',
    });
    expect(result.success).toBe(false);
    expect(result.error?.issues[0].path).toEqual(['confirm_password']);
  });

  it('nova palavra-passe com menos de 10 caracteres é recusada', () => {
    const result = changePasswordSchema.safeParse({
      current_password: 'actual',
      new_password: 'curta',
      confirm_password: 'curta',
    });
    expect(result.success).toBe(false);
  });
});
