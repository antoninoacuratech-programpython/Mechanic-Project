
import { SegmentedButtons } from '@/components/SegmentedButtons';

/** Filtro Activos / Inactivos / Todos das listagens. */
export type ActiveFilter = 'active' | 'inactive' | 'all';

export function activeParam(filter: ActiveFilter): boolean | undefined {
  return filter === 'all' ? undefined : filter === 'active';
}

export function ActiveFilterButtons({ value, onChange }: { value: ActiveFilter; onChange: (v: ActiveFilter) => void }) {
  return (
    <SegmentedButtons
      value={value}
      onValueChange={(v) => onChange(v as ActiveFilter)}
      buttons={[
        { value: 'active', label: 'Activos' },
        { value: 'inactive', label: 'Inactivos' },
        { value: 'all', label: 'Todos' },
      ]}
    />
  );
}
