import { Pressable, StyleSheet, View } from 'react-native';
import { Text } from 'react-native-paper';

import { SectionCard } from '@/components/SectionCard';
import { SegmentedButtons } from '@/components/SegmentedButtons';
import { ROLES } from '@/constants/roles';
import { fontFamily } from '@/theme/fonts';
import { AppIcon } from '@/theme/icons';
import { colors, radius, spacing } from '@/theme/tokens';
import type { Role } from '@/types/api';

export type RoleFilter = 'ALL' | Role;

const ICON: Record<RoleFilter, string> = {
  ALL: 'users',
  ADMIN: 'user-shield',
  MANAGER: 'user-tie',
  RECEPTIONIST: 'bell-concierge',
  WORKSHOP_CHIEF: 'user-gear',
  MECHANIC: 'wrench',
  WAREHOUSE: 'boxes-stacked',
  CASHIER: 'cash-register',
};

const OPTIONS: { value: RoleFilter; label: string }[] = [
  { value: 'ALL', label: 'Todos' },
  ...ROLES.map((role) => ({ value: role.value, label: role.plural })),
];

interface RolePanelProps {
  value: RoleFilter;
  onChange: (value: RoleFilter) => void;
  counts: Record<string, number>;
  /** Sem espaço para a coluna lateral: selector horizontal. */
  compact: boolean;
}

/** Perfis com o número de pessoas de cada um; escolher um filtra a lista. */
export function RolePanel({ value, onChange, counts, compact }: RolePanelProps) {
  if (compact) {
    return (
      <SegmentedButtons
        value={value}
        onValueChange={(v) => onChange(v as RoleFilter)}
        buttons={OPTIONS.map((o) => ({ value: o.value, label: `${o.label} (${counts[o.value] ?? 0})` }))}
      />
    );
  }
  return (
    <SectionCard title="Perfis" icon="id-card" flush style={styles.card}>
      <View style={styles.list} accessibilityRole="radiogroup">
        {OPTIONS.map((option) => {
          const active = option.value === value;
          const count = counts[option.value] ?? 0;
          return (
            <Pressable
              key={option.value}
              accessibilityRole="radio"
              accessibilityLabel={`${option.label}, ${count}`}
              accessibilityState={{ checked: active }}
              aria-checked={active}
              onPress={() => onChange(option.value)}
              style={(state) => [
                styles.item,
                // `hovered` só existe na Web (react-native-web).
                (state as { hovered?: boolean }).hovered && styles.hover,
                active && styles.active,
              ]}
            >
              <View style={styles.icon}>
                <AppIcon name={ICON[option.value]} size={14} color={active ? colors.orange700 : colors.textMuted} />
              </View>
              <Text style={[styles.label, active && styles.labelActive]}>{option.label}</Text>
              <Text style={[styles.count, active && styles.labelActive]}>{count}</Text>
            </Pressable>
          );
        })}
      </View>
    </SectionCard>
  );
}

const styles = StyleSheet.create({
  card: { width: 250 },
  list: { padding: spacing.sm, gap: 2 },
  item: { flexDirection: 'row', alignItems: 'center', gap: 10, minHeight: 40, paddingHorizontal: spacing.md, borderRadius: radius.sm },
  hover: { backgroundColor: colors.hover },
  active: { backgroundColor: colors.orange50 },
  icon: { width: 20, alignItems: 'center' },
  label: { flex: 1, fontSize: 14, color: colors.label },
  labelActive: { color: colors.orange700, fontFamily: fontFamily(600), fontWeight: '600' },
  count: { fontSize: 13, color: colors.textMuted, fontVariant: ['tabular-nums'] },
});
