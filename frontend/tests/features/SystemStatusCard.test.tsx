import { QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen } from '@testing-library/react-native';
import type { ReactNode } from 'react';
import { PaperProvider } from 'react-native-paper';

import { SystemStatusCard } from '@/features/system/SystemStatusCard';
import { createQueryClient } from '@/services/queryClient';
import { paperTheme } from '@/theme/theme';

const fetchMock = jest.fn();

// Na versão 14 da Testing Library, `render` e `fireEvent` são assíncronos.
async function renderWithProviders(ui: ReactNode) {
  const client = createQueryClient();
  // gcTime infinito: sem temporizadores de limpeza pendentes no fim do teste.
  client.setDefaultOptions({ queries: { retry: false, gcTime: Infinity } });
  return await render(
    <PaperProvider theme={paperTheme} settings={{ icon: () => null }}>
      <QueryClientProvider client={client}>{ui}</QueryClientProvider>
    </PaperProvider>,
  );
}

function json(status: number, body: unknown) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

beforeEach(() => {
  fetchMock.mockReset();
  globalThis.fetch = fetchMock as unknown as typeof fetch;
});

it('mostra os componentes operacionais', async () => {
  fetchMock.mockResolvedValue(
    json(200, { status: 'ok', components: { database: 'ok', redis: 'ok' } }),
  );

  await renderWithProviders(<SystemStatusCard />);

  expect(await screen.findByLabelText('Base de dados: Operacional')).toBeTruthy();
  expect(screen.getByLabelText('Cache e filas (Redis): Operacional')).toBeTruthy();
});

it('mostra dependência indisponível quando o backend responde 503', async () => {
  fetchMock.mockResolvedValue(
    json(503, { status: 'unavailable', components: { database: 'unavailable', redis: 'ok' } }),
  );

  await renderWithProviders(<SystemStatusCard />);

  expect(await screen.findByLabelText('Base de dados: Indisponível')).toBeTruthy();
});

it('mostra erro de ligação e permite tentar novamente', async () => {
  fetchMock.mockRejectedValueOnce(new TypeError('Network request failed'));
  fetchMock.mockResolvedValueOnce(
    json(200, { status: 'ok', components: { database: 'ok', redis: 'ok' } }),
  );

  await renderWithProviders(<SystemStatusCard />);

  expect(await screen.findByText(/Sem ligação ao servidor/)).toBeTruthy();
  await fireEvent.press(screen.getByText('Tentar novamente'));
  expect(await screen.findByLabelText('Base de dados: Operacional')).toBeTruthy();
});

it('mostra Redis "Não configurado" em desenvolvimento local sem Redis', async () => {
  fetchMock.mockResolvedValue(
    json(200, { status: 'ok', components: { database: 'ok', redis: 'not_configured' } }),
  );

  await renderWithProviders(<SystemStatusCard />);

  expect(await screen.findByLabelText('Cache e filas (Redis): Não configurado')).toBeTruthy();
  expect(screen.getByLabelText('Base de dados: Operacional')).toBeTruthy();
});
