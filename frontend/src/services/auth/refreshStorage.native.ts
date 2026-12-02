/**
 * Mobile: refresh token no armazenamento seguro do aparelho
 * (Keychain no iOS, Keystore no Android) — especificação §10, ADR-0007.
 */
import * as SecureStore from 'expo-secure-store';

const KEY = 'mecanicapro.refresh';

export const CLIENT_TYPE = 'mobile' as const;

export async function saveRefreshToken(token: string | undefined): Promise<void> {
  if (token) await SecureStore.setItemAsync(KEY, token);
}

export async function loadRefreshToken(): Promise<string | null> {
  return SecureStore.getItemAsync(KEY);
}

export async function clearRefreshToken(): Promise<void> {
  await SecureStore.deleteItemAsync(KEY);
}
