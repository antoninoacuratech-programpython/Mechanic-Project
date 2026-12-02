/**
 * Iconografia SysMach (GUIA-DE-ESTILO.md §5): Font Awesome 6 Free, estilo solid.
 *
 * Os ecrãs continuam a pedir ícones pelos nomes que já usavam; este mapa
 * converte-os para o equivalente FA6. Nomes sem equivalente caem no conjunto
 * anterior (Material Community), para nada ficar sem ícone.
 */
import FontAwesome6 from '@expo/vector-icons/FontAwesome6';
import MaterialCommunityIcons from '@expo/vector-icons/MaterialCommunityIcons';
import type { ComponentProps } from 'react';

type FaName = ComponentProps<typeof FontAwesome6>['name'];
type McName = ComponentProps<typeof MaterialCommunityIcons>['name'];

/** Ícones `regular` (contorno) que o guia permite: sino, ajuda, relógio, calendário. */
const REGULAR = new Set<FaName>(['bell', 'circle-question', 'clock', 'calendar']);

export const FA_ICONS: Record<string, FaName> = {
  // Navegação e marca (§3.1)
  'view-dashboard-outline': 'gauge-high',
  'view-column': 'table-columns',
  'clipboard-text-outline': 'clipboard-list',
  'file-document-outline': 'file-invoice',
  'calendar-month-outline': 'calendar-days',
  'clipboard-pulse-outline': 'stethoscope',
  'account-box-outline': 'users',
  'car-outline': 'car',
  'boxes-stacked': 'boxes-stacked',
  'account-wrench-outline': 'user-gear',
  'account-wrench': 'user-gear',
  'account-group-outline': 'users-gear',
  garage: 'warehouse',
  'garage-variant': 'warehouse',
  'office-building-cog-outline': 'gear',
  'account-circle-outline': 'circle-user',
  // Acções
  plus: 'plus',
  'pencil-outline': 'pen',
  'delete-outline': 'trash-can',
  close: 'xmark',
  check: 'check',
  'check-circle-outline': 'circle-check',
  'arrow-left': 'arrow-left',
  'chevron-left': 'chevron-left',
  'chevron-right': 'chevron-right',
  'dots-vertical': 'ellipsis-vertical',
  magnify: 'magnifying-glass',
  menu: 'bars',
  logout: 'right-from-bracket',
  refresh: 'rotate-right',
  'content-save-outline': 'floppy-disk',
  'send-outline': 'paper-plane',
  'swap-horizontal': 'right-left',
  'archive-outline': 'box-archive',
  'archive-arrow-up-outline': 'box-open',
  'lock-open-variant-outline': 'lock-open',
  'lock-outline': 'lock',
  'eye-outline': 'eye',
  'eye-off-outline': 'eye-slash',
  'email-outline': 'envelope',
  play: 'play',
  pause: 'pause',
  'play-circle-outline': 'circle-play',
  'pause-circle-outline': 'circle-pause',
  'camera-plus-outline': 'camera',
  'book-open-variant': 'book-open',
  // Entidades
  account: 'user',
  'account-plus-outline': 'user-plus',
  'account-edit-outline': 'user-pen',
  'account-check-outline': 'user-check',
  'account-off-outline': 'user-slash',
  'account-search-outline': 'magnifying-glass',
  domain: 'building',
  'domain-plus': 'building',
  'office-building-outline': 'building',
  car: 'car',
  'car-wrench': 'car-side',
  'car-off': 'car-burst',
  speedometer: 'gauge',
  'tag-outline': 'tag',
  'tag-multiple-outline': 'tags',
  'calendar-clock': 'calendar-days',
  'calendar-plus': 'calendar-plus',
  'calendar-remove-outline': 'calendar-xmark',
  'clipboard-plus-outline': 'clipboard-list',
  'clipboard-search-outline': 'clipboard-list',
  'file-document-edit-outline': 'file-invoice',
  'clock-alert-outline': 'clock',
  'alert-circle-outline': 'circle-exclamation',
  'shield-lock-outline': 'shield-halved',
  'cellphone-link': 'mobile-screen',
};

const FA_GLYPHS: Record<string, number> = FontAwesome6.getRawGlyphMap();

export function faName(name: string): FaName | undefined {
  return FA_ICONS[name] ?? (name in FA_GLYPHS ? (name as FaName) : undefined);
}

export function AppIcon({ name, size, color }: { name: string; size: number; color?: string }) {
  const fa = faName(name);
  if (fa) {
    // FA6 desenha mais largo que o Material: reduz ligeiramente para o mesmo peso visual.
    return (
      <FontAwesome6 name={fa} size={Math.round(size * 0.85)} color={color} solid={!REGULAR.has(fa)} />
    );
  }
  return <MaterialCommunityIcons name={name as McName} size={size} color={color} />;
}
