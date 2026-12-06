import { RadioButton } from 'react-native-paper';

import { ROLES } from '@/constants/roles';
import type { Role } from '@/types/api';

interface RoleRadioGroupProps {
  value: Role;
  onChange: (role: Role) => void;
  /** Perfis que podem ser escolhidos (por omissão, todos). */
  allowed?: Role[];
}

/** Escolha do perfil do utilizador. */
export function RoleRadioGroup({ value, onChange, allowed }: RoleRadioGroupProps) {
  return (
    <RadioButton.Group value={value} onValueChange={(next) => onChange(next as Role)}>
      {ROLES.filter((role) => !allowed || allowed.includes(role.value)).map((role) => (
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
