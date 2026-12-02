import type { ReactNode } from 'react';

import { getErrorMessage } from '@/services/api/errors';

import { ErrorState } from './ErrorState';
import { LoadingState } from './LoadingState';

interface QueryStateProps<T> {
  query: {
    data: T | undefined;
    error: unknown;
    isPending: boolean;
    refetch: () => unknown;
  };
  loadingMessage?: string;
  children: (data: T) => ReactNode;
}

/** Estados de carregamento, erro e dados de uma consulta (especificação §10). */
export function QueryState<T>({ query, loadingMessage, children }: QueryStateProps<T>) {
  if (query.isPending) return <LoadingState message={loadingMessage} />;
  if (query.error || query.data === undefined) {
    return (
      <ErrorState message={getErrorMessage(query.error)} onRetry={() => void query.refetch()} />
    );
  }
  return <>{children(query.data)}</>;
}
