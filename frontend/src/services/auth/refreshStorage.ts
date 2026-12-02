/**
 * Web: o refresh token vive num cookie HttpOnly gerido pelo browser (ADR-0007).
 * O JavaScript não o lê nem o guarda — estas funções não fazem nada na Web.
 * A versão mobile está em `refreshStorage.native.ts` (SecureStore).
 */

export const CLIENT_TYPE = 'web' as const;

export async function saveRefreshToken(_token: string | undefined): Promise<void> {}

export async function loadRefreshToken(): Promise<string | null> {
  return null;
}

export async function clearRefreshToken(): Promise<void> {}
