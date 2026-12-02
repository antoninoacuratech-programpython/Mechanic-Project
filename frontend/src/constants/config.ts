/**
 * Configuração da aplicação vinda de variáveis de ambiente públicas.
 *
 * O Expo substitui `process.env.EXPO_PUBLIC_*` no momento do build, por isso
 * cada variável tem de ser lida pelo nome completo (sem acesso dinâmico).
 */

export type AppEnv = 'development' | 'staging' | 'production';

export const API_URL = (process.env.EXPO_PUBLIC_API_URL ?? '').replace(/\/+$/, '');

export const APP_ENV = (process.env.EXPO_PUBLIC_ENV ?? 'development') as AppEnv;

/** Tempo máximo de espera por uma resposta da API (redes móveis lentas). */
export const API_TIMEOUT_MS = 15_000;

/**
 * Escritas esperam mais: uma escrita abandonada pelo cliente pode ser gravada
 * na mesma no servidor, e o utilizador veria um erro falso (movimentos de stock
 * fazem várias operações com bloqueio).
 */
export const API_WRITE_TIMEOUT_MS = 45_000;
