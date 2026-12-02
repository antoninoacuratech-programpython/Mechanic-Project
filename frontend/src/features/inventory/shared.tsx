import { StyleSheet, View } from 'react-native';
import { Chip, Text } from 'react-native-paper';

import { useWorkshops } from '@/features/workshops/queries';
import { colors, spacing, type StatusTone } from '@/theme/tokens';
import type { MovementType, ToolCondition } from '@/types/api';

export const MOVEMENT_TONE: Record<MovementType, StatusTone> = {
  ENTRADA: 'success',
  TRANSF_ENTRADA: 'success',
  DEVOLUCAO: 'success',
  AJUSTE_POS: 'info',
  SAIDA: 'progress',
  TRANSF_SAIDA: 'progress',
  AJUSTE_NEG: 'danger',
};

export const TOOL_TONE: Record<ToolCondition, StatusTone> = {
  OPERACIONAL: 'success',
  EM_REPARACAO: 'warning',
  AVARIADA: 'danger',
  ABATIDA: 'delivered',
};

export const TOOL_CONDITIONS: { value: ToolCondition; label: string }[] = [
  { value: 'OPERACIONAL', label: 'Operacional' },
  { value: 'EM_REPARACAO', label: 'Em reparação' },
  { value: 'AVARIADA', label: 'Avariada' },
  { value: 'ABATIDA', label: 'Abatida' },
];

/**
 * Converte o texto escrito (aceita vírgula decimal, `1.250,5` ou `1250.5`)
 * para o decimal da API. Devolve null se não for um número.
 */
export function toDecimal(text: string, { allowNegative = false } = {}): string | null {
  let value = text.trim().replace(/\s/g, '');
  if (!value) return null;
  if (value.includes(',')) value = value.replace(/\./g, '').replace(',', '.');
  const pattern = allowNegative ? /^-?\d+(\.\d+)?$/ : /^\d+(\.\d+)?$/;
  return pattern.test(value) ? value : null;
}

/** Oficinas activas para escolher (selecção única). */
export function WorkshopChips({
  value,
  onChange,
  label = 'Oficina',
  exclude,
}: {
  value: string | null;
  onChange: (id: string) => void;
  label?: string;
  exclude?: string | null;
}) {
  const workshops = useWorkshops('');
  const active = (workshops.data?.results ?? []).filter((w) => w.is_active && w.id !== exclude);
  return (
    <View style={styles.block}>
      <Text variant="labelLarge">{label}</Text>
      <View style={styles.chips}>
        {active.map((w) => (
          <Chip key={w.id} icon="warehouse" selected={value === w.id} showSelectedOverlay onPress={() => onChange(w.id)}>
            {w.name}
          </Chip>
        ))}
        {workshops.isPending ? <Text style={styles.muted}>A carregar oficinas…</Text> : null}
      </View>
    </View>
  );
}

/** Escolhe automaticamente a única oficina activa. */
export function useSingleWorkshop(): string | null {
  const workshops = useWorkshops('');
  const active = (workshops.data?.results ?? []).filter((w) => w.is_active);
  return active.length === 1 ? active[0].id : null;
}

const styles = StyleSheet.create({
  block: { gap: spacing.xs },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm },
  muted: { color: colors.textMuted },
});
