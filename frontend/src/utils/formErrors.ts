/**
 * Mapeia os erros de validação do backend (`error.fields`) para os campos do
 * formulário. As regras de negócio ficam no backend; o formulário só mostra.
 */
import type { FieldValues, Path, UseFormSetError } from 'react-hook-form';

import { ApiError } from '@/services/api/errors';

function firstMessage(value: unknown): string | null {
  if (typeof value === 'string') return value;
  if (Array.isArray(value)) {
    for (const item of value) {
      const message = firstMessage(item);
      if (message) return message;
    }
  }
  if (value && typeof value === 'object') {
    for (const item of Object.values(value)) {
      const message = firstMessage(item);
      if (message) return message;
    }
  }
  return null;
}

/**
 * Aplica os erros de campo conhecidos ao formulário.
 * Devolve `true` se algum erro foi associado a um campo (o chamador pode então
 * dispensar a mensagem geral).
 */
export function applyFieldErrors<T extends FieldValues>(
  error: unknown,
  setError: UseFormSetError<T>,
  fieldMap: Partial<Record<string, Path<T>>> = {},
): boolean {
  if (!(error instanceof ApiError)) return false;
  let applied = false;
  for (const [apiField, value] of Object.entries(error.fields)) {
    const field = (fieldMap[apiField] ?? apiField) as Path<T>;
    const message = firstMessage(value);
    if (message) {
      setError(field, { type: 'server', message });
      applied = true;
    }
  }
  return applied;
}
