import { RadioButton } from 'react-native-paper';

import { ROLES } from '@/constants/roles';
import type { Role } from '@/types/api';

interface RoleRadioGroupProps {
  value: Role;
  onChange: (role: Role) => void;
}

/** Escolha de perfil: Administrador, Recepcionista ou Mecânico. */
export function RoleRadioGroup({ value, onChange }: RoleRadioGroupProps) {
  return (
    <RadioButton.Group value={value} onValueChange={(next) => onChange(next as Role)}>
      {ROLES.map((role) => (
        <RadioButton.Item
          key={role.value}
          label={`${role.label} — ${role.description}`}
          value={role.value}
          position="leading"
          labelStyle={{ textAlign: 'left' }}
        />
      ))}
    </RadioButton.Group>
  );
}
