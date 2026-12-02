import { RadioButton } from 'react-native-paper';

import { STAFF_ROLES } from '@/constants/roles';
import type { StaffRole } from '@/types/api';

interface RoleRadioGroupProps {
  value: StaffRole;
  onChange: (role: StaffRole) => void;
}

/** Escolha de perfil. O backend recusa (ROLE_NOT_ALLOWED) perfis acima do próprio. */
export function RoleRadioGroup({ value, onChange }: RoleRadioGroupProps) {
  return (
    <RadioButton.Group value={value} onValueChange={(next) => onChange(next as StaffRole)}>
      {STAFF_ROLES.map((role) => (
        <RadioButton.Item key={role.value} label={role.label} value={role.value} position="leading" />
      ))}
    </RadioButton.Group>
  );
}
