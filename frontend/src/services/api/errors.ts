/**
 * Erros da camada de comunicação com a API.
 *
 * O backend devolve sempre o formato de 05_API_DOCUMENTATION.md §4:
 *   { "error": { code, message, details, fields, request_id } }
 */

export interface ApiErrorBody {
  error: {
    code: string;
    message: string;
    details?: Record<string, unknown>;
    fields?: Record<string, unknown>;
    request_id?: string;
  };
}

function isApiErrorBody(value: unknown): value is ApiErrorBody {
  if (typeof value !== 'object' || value === null || !('error' in value)) return false;
  const error = (value as { error: unknown }).error;
  return (
    typeof error === 'object' &&
    error !== null &&
    typeof (error as { code?: unknown }).code === 'string' &&
    typeof (error as { message?: unknown }).message === 'string'
  );
}

const GENERIC_MESSAGES: Record<number, string> = {
  401: 'A sua sessão expirou. Inicie sessão novamente.',
  403: 'Não tem permissão para realizar esta operação.',
  404: 'O recurso pedido não existe.',
  429: 'Demasiados pedidos. Tente novamente dentro de instantes.',
};

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly details: Record<string, unknown>;
  readonly fields: Record<string, unknown>;
  readonly requestId: string | null;

  constructor(params: {
    status: number;
    code: string;
    message: string;
    details?: Record<string, unknown>;
    fields?: Record<string, unknown>;
    requestId?: string | null;
  }) {
    super(params.message);
    this.name = 'ApiError';
    this.status = params.status;
    this.code = params.code;
    this.details = params.details ?? {};
    this.fields = params.fields ?? {};
    this.requestId = params.requestId ?? null;
  }

  static fromResponse(status: number, body: unknown, headerRequestId: string | null): ApiError {
    if (isApiErrorBody(body)) {
      return new ApiError({
        status,
        code: body.error.code,
        message: body.error.message,
        details: body.error.details,
        fields: body.error.fields,
        requestId: body.error.request_id ?? headerRequestId,
      });
    }
    return new ApiError({
      status,
      code: `HTTP_${status}`,
      message: GENERIC_MESSAGES[status] ?? 'Ocorreu um erro inesperado. Tente novamente mais tarde.',
      requestId: headerRequestId,
    });
  }
}

export type NetworkErrorReason = 'offline' | 'timeout';

export class NetworkError extends Error {
  readonly reason: NetworkErrorReason;

  constructor(reason: NetworkErrorReason, cause?: unknown) {
    super(
      reason === 'timeout'
        ? 'O servidor demorou demasiado a responder. Tente novamente.'
        : 'Sem ligação ao servidor. Verifique a sua ligação à internet.',
      { cause },
    );
    this.name = 'NetworkError';
    this.reason = reason;
  }
}

/** Mensagem apresentável ao utilizador para qualquer erro. */
/**
 * Falha transitória: sem rede, tempo esgotado ou erro do servidor (5xx).
 * Distingue-se de uma recusa definitiva (ex.: 401 sessão expirada).
 */
export function isTransientError(error: unknown): boolean {
  if (error instanceof NetworkError) return true;
  return error instanceof ApiError && error.status >= 500;
}

export function getErrorMessage(error: unknown): string {
  if (error instanceof ApiError || error instanceof NetworkError) return error.message;
  return 'Ocorreu um erro inesperado. Tente novamente mais tarde.';
}
