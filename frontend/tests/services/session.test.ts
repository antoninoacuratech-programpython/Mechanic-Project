import { apiRequest, getAccessToken, setAccessToken, setSessionHandlers } from '@/services/api/client';
import { ApiError, isTransientError, NetworkError } from '@/services/api/errors';

function json(status: number, body: unknown) {
  return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });
}

const fetchMock = jest.fn();

beforeEach(() => {
  fetchMock.mockReset();
  globalThis.fetch = fetchMock as unknown as typeof fetch;
  setAccessToken(null);
  setSessionHandlers(null);
});

describe('token de acesso e renovação automática', () => {
  it('envia o token de acesso no cabeçalho Authorization', async () => {
    setAccessToken('abc');
    fetchMock.mockResolvedValue(json(200, {}));

    await apiRequest('/x/');

    expect(fetchMock.mock.calls[0][1].headers.Authorization).toBe('Bearer abc');
  });

  it('não envia o token em pedidos públicos (skipAuth)', async () => {
    setAccessToken('abc');
    fetchMock.mockResolvedValue(json(200, {}));

    await apiRequest('/login/', { skipAuth: true });

    expect(fetchMock.mock.calls[0][1].headers.Authorization).toBeUndefined();
  });

  it('em 401 renova a sessão e repete o pedido com o token novo', async () => {
    setAccessToken('velho');
    const refresh = jest.fn(async () => {
      setAccessToken('novo');
      return true;
    });
    setSessionHandlers({ refresh, onExpired: jest.fn() });
    fetchMock.mockResolvedValueOnce(json(401, { error: { code: 'TOKEN_NOT_VALID', message: 'x' } }));
    fetchMock.mockResolvedValueOnce(json(200, { ok: true }));

    await expect(apiRequest('/x/')).resolves.toEqual({ ok: true });
    expect(refresh).toHaveBeenCalledTimes(1);
    expect(fetchMock.mock.calls[1][1].headers.Authorization).toBe('Bearer novo');
  });

  it('pedidos simultâneos com 401 partilham UMA única renovação', async () => {
    let release!: () => void;
    const refresh = jest.fn(
      () =>
        new Promise<boolean>((resolve) => {
          release = () => {
            setAccessToken('novo');
            resolve(true);
          };
        }),
    );
    setSessionHandlers({ refresh, onExpired: jest.fn() });
    fetchMock.mockImplementation(async (_url: string, init: RequestInit) =>
      (init.headers as Record<string, string>).Authorization === 'Bearer novo'
        ? json(200, { ok: true })
        : json(401, { error: { code: 'TOKEN_NOT_VALID', message: 'x' } }),
    );

    const requests = Promise.all([apiRequest('/a/'), apiRequest('/b/'), apiRequest('/c/')]);
    await new Promise((resolve) => setTimeout(resolve, 0));
    release();

    await expect(requests).resolves.toHaveLength(3);
    expect(refresh).toHaveBeenCalledTimes(1);
  });

  it('se a renovação falhar, termina a sessão e propaga o 401', async () => {
    const onExpired = jest.fn();
    setSessionHandlers({ refresh: async () => false, onExpired });
    fetchMock.mockResolvedValue(json(401, { error: { code: 'SESSION_REVOKED', message: 'Terminada.' } }));

    const error = (await apiRequest('/x/').catch((e: unknown) => e)) as ApiError;

    expect(error.code).toBe('SESSION_REVOKED');
    expect(onExpired).toHaveBeenCalledTimes(1);
  });

  it('falha de rede na renovação NÃO termina a sessão (propaga o erro de rede)', async () => {
    const onExpired = jest.fn();
    setSessionHandlers({
      refresh: async () => {
        throw new NetworkError('offline');
      },
      onExpired,
    });
    fetchMock.mockResolvedValue(json(401, { error: { code: 'TOKEN_NOT_VALID', message: 'x' } }));

    await expect(apiRequest('/x/')).rejects.toBeInstanceOf(NetworkError);
    expect(onExpired).not.toHaveBeenCalled();
  });

  it('classifica falhas transitórias (rede e 5xx) e definitivas (4xx)', () => {
    expect(isTransientError(new NetworkError('timeout'))).toBe(true);
    expect(isTransientError(new ApiError({ status: 503, code: 'X', message: 'x' }))).toBe(true);
    expect(isTransientError(new ApiError({ status: 401, code: 'X', message: 'x' }))).toBe(false);
    expect(isTransientError(new Error('x'))).toBe(false);
  });

  it('não tenta renovar pedidos públicos que recebem 401 (ex.: login errado)', async () => {
    const refresh = jest.fn(async () => true);
    setSessionHandlers({ refresh, onExpired: jest.fn() });
    fetchMock.mockResolvedValue(json(401, { error: { code: 'INVALID_CREDENTIALS', message: 'x' } }));

    await expect(apiRequest('/login/', { skipAuth: true })).rejects.toBeInstanceOf(ApiError);
    expect(refresh).not.toHaveBeenCalled();
  });

  it('envia FormData sem Content-Type JSON (multipart) e com o token', async () => {
    setAccessToken('abc');
    fetchMock.mockResolvedValue(json(201, { id: '1' }));
    const form = new FormData();
    form.append('caption', 'Disco');

    await apiRequest('/upload/', { method: 'POST', body: form });

    const [, init] = fetchMock.mock.calls[0];
    expect(init.body).toBe(form);
    expect(init.headers['Content-Type']).toBeUndefined();
    expect(init.headers.Authorization).toBe('Bearer abc');
  });

  it('devolve Blob quando responseType é blob', async () => {
    fetchMock.mockResolvedValue(new Response(new Blob(['img']), { status: 200 }));

    const blob = await apiRequest<Blob>('/foto/', { responseType: 'blob' });

    expect(await blob.text()).toBe('img');
  });

  it('constrói a query string sem valores vazios', async () => {
    fetchMock.mockResolvedValue(json(200, {}));

    await apiRequest('/x/', { query: { search: 'lda óleo', page: 2, empty: '', none: undefined } });

    expect(fetchMock.mock.calls[0][0]).toMatch(/\/x\/\?search=lda%20%C3%B3leo&page=2$/);
    expect(getAccessToken()).toBeNull();
  });
});
