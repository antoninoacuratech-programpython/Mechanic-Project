/**
 * Cliente HTTP central. Toda a comunicação com o backend passa por aqui.
 *
 * Responsabilidades: URL base, cabeçalhos JSON, tempo limite, conversão de
 * erros, token de acesso e renovação automática da sessão.
 *
 * O access token vive apenas em memória (ADR-0007). Quando um pedido recebe
 * 401, o cliente pede UMA renovação (partilhada por todos os pedidos que
 * falharem em simultâneo) e repete o pedido uma vez. Se a renovação falhar,
 * avisa a camada de sessão para terminar a sessão.
 */

import { Platform } from 'react-native';

import { API_TIMEOUT_MS, API_URL, API_WRITE_TIMEOUT_MS } from '@/constants/config';

import { ApiError, NetworkError } from './errors';

export type HttpMethod = 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE';

export interface RequestOptions {
  method?: HttpMethod;
  body?: unknown;
  query?: Record<string, string | number | boolean | undefined | null>;
  headers?: Record<string, string>;
  timeoutMs?: number;
  /** Estados não-2xx que devem ser tratados como resposta válida (ex.: 503 na saúde). */
  acceptStatuses?: number[];
  /** Cancelamento externo (ex.: TanStack Query ao desmontar o ecrã). */
  signal?: AbortSignal;
  /** Não envia o token nem tenta renovar a sessão (login, refresh, endpoints públicos). */
  skipAuth?: boolean;
  /** `blob` para ficheiros protegidos (ex.: fotografias): devolve um Blob em vez de JSON. */
  responseType?: 'json' | 'blob';
}

function isFormData(body: unknown): body is FormData {
  return typeof FormData !== 'undefined' && body instanceof FormData;
}

// --- Token de acesso (memória) ---------------------------------------------------

let accessToken: string | null = null;

export function setAccessToken(token: string | null): void {
  accessToken = token;
}

export function getAccessToken(): string | null {
  return accessToken;
}

// --- Ligação à camada de sessão ------------------------------------------------

interface SessionHandlers {
  /** Renova a sessão; devolve true se houver um access token novo. */
  refresh: () => Promise<boolean>;
  /** Sessão irrecuperável (refresh inválido, sessão revogada). */
  onExpired: () => void;
}

let handlers: SessionHandlers | null = null;
let refreshInFlight: Promise<boolean> | null = null;

export function setSessionHandlers(next: SessionHandlers | null): void {
  handlers = next;
}

function refreshOnce(): Promise<boolean> {
  if (!handlers) return Promise.resolve(false);
  if (!refreshInFlight) {
    refreshInFlight = handlers.refresh().finally(() => {
      refreshInFlight = null;
    });
  }
  return refreshInFlight;
}

// --- Pedidos -------------------------------------------------------------------

async function parseBody(response: Response): Promise<unknown> {
  if (response.status === 204) return undefined;
  const text = await response.text();
  if (!text) return undefined;
  try {
    return JSON.parse(text);
  } catch {
    return text;
  }
}

function buildUrl(path: string, query?: RequestOptions['query']): string {
  const url = `${API_URL}${path}`;
  if (!query) return url;
  const params = Object.entries(query)
    .filter(([, value]) => value !== undefined && value !== null && value !== '')
    .map(([key, value]) => `${encodeURIComponent(key)}=${encodeURIComponent(String(value))}`);
  return params.length ? `${url}?${params.join('&')}` : url;
}

async function send(path: string, options: RequestOptions): Promise<Response> {
  const { method = 'GET', body, headers = {} } = options;
  const timeoutMs = options.timeoutMs ?? (method === 'GET' ? API_TIMEOUT_MS : API_WRITE_TIMEOUT_MS);
  // Multipart (uploads): o browser define o Content-Type com o boundary.
  const form = isFormData(body);

  const controller = new AbortController();
  let timedOut = false;
  const timer = setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, timeoutMs);
  const forwardAbort = () => controller.abort();
  options.signal?.addEventListener('abort', forwardAbort);

  try {
    return await fetch(buildUrl(path, options.query), {
      method,
      headers: {
        Accept: 'application/json',
        ...(body !== undefined && !form ? { 'Content-Type': 'application/json' } : {}),
        ...(!options.skipAuth && accessToken ? { Authorization: `Bearer ${accessToken}` } : {}),
        ...headers,
      },
      body: form ? body : body !== undefined ? JSON.stringify(body) : undefined,
      signal: controller.signal,
      // Web: necessário para o cookie HttpOnly do refresh (ADR-0007).
      ...(Platform.OS === 'web' ? { credentials: 'include' as const } : {}),
    });
  } catch (cause) {
    // Cancelamento pedido pelo chamador: propaga sem transformar em erro de rede.
    if (options.signal?.aborted) throw cause;
    throw new NetworkError(timedOut ? 'timeout' : 'offline', cause);
  } finally {
    clearTimeout(timer);
    options.signal?.removeEventListener('abort', forwardAbort);
  }
}

export async function apiRequest<T>(path: string, options: RequestOptions = {}): Promise<T> {
  let response = await send(path, options);

  if (response.status === 401 && !options.skipAuth && handlers) {
    const renewed = await refreshOnce();
    if (renewed) {
      response = await send(path, options);
    }
    if (!renewed || response.status === 401) {
      handlers?.onExpired();
    }
  }

  if (options.responseType === 'blob' && response.ok) {
    return (await response.blob()) as T;
  }
  const data = await parseBody(response);
  if (response.ok || (options.acceptStatuses ?? []).includes(response.status)) {
    return data as T;
  }
  throw ApiError.fromResponse(response.status, data, response.headers.get('X-Request-ID'));
}
