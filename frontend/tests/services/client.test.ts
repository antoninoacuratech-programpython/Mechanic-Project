import { apiRequest } from '@/services/api/client';
import { ApiError, getErrorMessage, NetworkError } from '@/services/api/errors';
import { shouldRetry } from '@/services/queryClient';

function jsonResponse(status: number, body: unknown, headers: Record<string, string> = {}) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json', ...headers },
  });
}

const fetchMock = jest.fn();

beforeEach(() => {
  fetchMock.mockReset();
  globalThis.fetch = fetchMock as unknown as typeof fetch;
});

describe('apiRequest', () => {
  it('devolve o corpo JSON numa resposta 2xx', async () => {
    fetchMock.mockResolvedValue(jsonResponse(200, { status: 'ok' }));

    await expect(apiRequest('/api/health/live/')).resolves.toEqual({ status: 'ok' });
    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toMatch(/\/api\/health\/live\/$/);
    expect(init.method).toBe('GET');
    expect(init.headers.Accept).toBe('application/json');
    expect(init.headers['Content-Type']).toBeUndefined();
  });

  it('envia JSON quando há corpo', async () => {
    fetchMock.mockResolvedValue(new Response(null, { status: 204 }));

    await expect(apiRequest('/x/', { method: 'POST', body: { a: 1 } })).resolves.toBeUndefined();
    const [, init] = fetchMock.mock.calls[0];
    expect(init.body).toBe('{"a":1}');
    expect(init.headers['Content-Type']).toBe('application/json');
  });

  it('converte o formato de erro do backend em ApiError', async () => {
    fetchMock.mockResolvedValue(
      jsonResponse(409, {
        error: {
          code: 'INVALID_TRANSITION',
          message: 'Transição inválida.',
          details: { from: 'CONCLUIDA' },
          fields: {},
          request_id: 'abc123',
        },
      }),
    );

    const error = await apiRequest('/x/').catch((e: unknown) => e);
    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({
      status: 409,
      code: 'INVALID_TRANSITION',
      message: 'Transição inválida.',
      details: { from: 'CONCLUIDA' },
      requestId: 'abc123',
    });
  });

  it('usa mensagem genérica quando o corpo não segue o formato', async () => {
    fetchMock.mockResolvedValue(
      new Response('<html>Bad gateway</html>', {
        status: 502,
        headers: { 'X-Request-ID': 'rid-1' },
      }),
    );

    const error = (await apiRequest('/x/').catch((e: unknown) => e)) as ApiError;
    expect(error.code).toBe('HTTP_502');
    expect(error.requestId).toBe('rid-1');
    expect(getErrorMessage(error)).toMatch(/erro inesperado/);
  });

  it('aceita estados explicitamente permitidos', async () => {
    const body = { status: 'unavailable', components: { database: 'unavailable', redis: 'ok' } };
    fetchMock.mockResolvedValue(jsonResponse(503, body));

    await expect(apiRequest('/x/', { acceptStatuses: [503] })).resolves.toEqual(body);
  });

  it('transforma falha de rede em NetworkError offline', async () => {
    fetchMock.mockRejectedValue(new TypeError('Network request failed'));

    const error = (await apiRequest('/x/').catch((e: unknown) => e)) as NetworkError;
    expect(error).toBeInstanceOf(NetworkError);
    expect(error.reason).toBe('offline');
  });

  it('transforma tempo excedido em NetworkError timeout', async () => {
    fetchMock.mockImplementation(
      (_url: string, init: RequestInit) =>
        new Promise((_resolve, reject) => {
          init.signal?.addEventListener('abort', () => reject(new Error('aborted')));
        }),
    );

    const error = (await apiRequest('/x/', { timeoutMs: 10 }).catch((e: unknown) => e)) as NetworkError;
    expect(error).toBeInstanceOf(NetworkError);
    expect(error.reason).toBe('timeout');
  });
});

describe('shouldRetry', () => {
  it('não repete erros 4xx', () => {
    expect(shouldRetry(0, new ApiError({ status: 403, code: 'X', message: 'x' }))).toBe(false);
  });

  it('repete erros 5xx e de rede até 2 vezes', () => {
    const serverError = new ApiError({ status: 500, code: 'X', message: 'x' });
    expect(shouldRetry(0, serverError)).toBe(true);
    expect(shouldRetry(1, new NetworkError('offline'))).toBe(true);
    expect(shouldRetry(2, new NetworkError('offline'))).toBe(false);
  });
});
