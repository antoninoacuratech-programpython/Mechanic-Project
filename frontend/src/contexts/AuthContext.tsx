/**
 * Estado da sessão no cliente (apenas experiência: a autorização é sempre do backend).
 *
 * - Arranque: tenta renovar a sessão em silêncio (Web: cookie HttpOnly;
 *   mobile: refresh no SecureStore). Sem sessão → ecrã de login.
 * - Liga-se ao cliente HTTP: renovação automática em 401 e fim de sessão
 *   quando já não é recuperável.
 * - Falhas de rede ou do servidor nunca terminam a sessão: no arranque repete
 *   com espera crescente; a meio da sessão o pedido falha com "sem ligação".
 */
import { useQueryClient } from '@tanstack/react-query';
import {
  createContext,
  type ReactNode,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
} from 'react';

import * as authApi from '@/services/api/auth';
import { setAccessToken, setSessionHandlers } from '@/services/api/client';
import { isTransientError } from '@/services/api/errors';
import {
  clearRefreshToken,
  loadRefreshToken,
  saveRefreshToken,
} from '@/services/auth/refreshStorage';
import type { Session, TokenResponse } from '@/types/api';

export type AuthStatus = 'loading' | 'signedOut' | 'signedIn';

/** Esperas entre tentativas de restaurar a sessão no arranque (~30 s no total). */
const STARTUP_RETRY_DELAYS_MS = [1000, 2000, 4000, 8000, 15000];

const sleep = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

interface AuthContextValue {
  status: AuthStatus;
  session: Session | null;
  /** Sessão terminada por expiração/revogação (para avisar no ecrã de login). */
  expired: boolean;
  login: (email: string, password: string) => Promise<Session>;
  selectTenant: (membershipId: string) => Promise<Session>;
  applyTokens: (response: TokenResponse) => Promise<Session>;
  reloadSession: () => Promise<void>;
  logout: () => Promise<void>;
  /** Limpa a sessão local sem chamar a API (ex.: após alterar a palavra-passe). */
  endLocally: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();
  const [status, setStatus] = useState<AuthStatus>('loading');
  const [session, setSession] = useState<Session | null>(null);
  const [expired, setExpired] = useState(false);
  const statusRef = useRef<AuthStatus>('loading');

  const updateStatus = useCallback((next: AuthStatus) => {
    statusRef.current = next;
    setStatus(next);
  }, []);

  const applyTokens = useCallback(
    async (response: TokenResponse) => {
      setAccessToken(response.access);
      await saveRefreshToken(response.refresh);
      setSession(response.session);
      setExpired(false);
      updateStatus('signedIn');
      return response.session;
    },
    [updateStatus],
  );

  const endLocally = useCallback(async () => {
    setAccessToken(null);
    await clearRefreshToken();
    setSession(null);
    queryClient.clear();
    updateStatus('signedOut');
  }, [queryClient, updateStatus]);

  /**
   * Renova a sessão. Devolve false só quando o servidor recusa o refresh (sessão
   * terminada). Falhas transitórias (sem rede, servidor em baixo) são relançadas:
   * não podem terminar a sessão — em Angola a ligação cai com frequência.
   */
  const tryRefresh = useCallback(async (): Promise<boolean> => {
    try {
      await applyTokens(await authApi.refresh(await loadRefreshToken()));
      return true;
    } catch (error) {
      if (isTransientError(error)) throw error;
      return false;
    }
  }, [applyTokens]);

  // Ligação ao cliente HTTP (renovação automática e fim de sessão).
  useEffect(() => {
    setSessionHandlers({
      refresh: tryRefresh,
      onExpired: () => {
        if (statusRef.current === 'signedIn') setExpired(true);
        void endLocally();
      },
    });
    return () => setSessionHandlers(null);
  }, [tryRefresh, endLocally]);

  // Arranque: sessão anterior? Falhas transitórias repetem com espera crescente
  // antes de desistir (o refresh continua guardado para a próxima tentativa).
  useEffect(() => {
    let cancelled = false;
    void (async () => {
      for (let attempt = 0; ; attempt += 1) {
        try {
          if (!(await tryRefresh()) && !cancelled) updateStatus('signedOut');
          return;
        } catch {
          if (cancelled) return;
          if (attempt >= STARTUP_RETRY_DELAYS_MS.length) {
            updateStatus('signedOut');
            return;
          }
          await sleep(STARTUP_RETRY_DELAYS_MS[attempt]);
        }
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [tryRefresh, updateStatus]);

  const value = useMemo<AuthContextValue>(
    () => ({
      status,
      session,
      expired,
      applyTokens,
      endLocally,
      login: async (email, password) => applyTokens(await authApi.login(email, password)),
      selectTenant: async (membershipId) => {
        queryClient.clear(); // dados da empresa anterior nunca se misturam
        return applyTokens(await authApi.selectTenant(membershipId));
      },
      reloadSession: async () => setSession(await authApi.getSession()),
      logout: async () => {
        try {
          await authApi.logout(await loadRefreshToken());
        } catch {
          // Logout é idempotente: mesmo sem rede, a sessão local termina.
        }
        await endLocally();
      },
    }),
    [status, session, expired, applyTokens, endLocally, queryClient],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const value = useContext(AuthContext);
  if (!value) throw new Error('useAuth tem de ser usado dentro de <AuthProvider>.');
  return value;
}

/** Permissões RBAC da empresa activa — só para adaptar a interface. */
export function usePermission(code: string): boolean {
  const { session } = useAuth();
  return session?.permissions.includes(code) ?? false;
}
