/**
 * Componentes do Paper com o acabamento SysMach (raios, contornos e cores).
 * A API é a do Paper: os ecrãs importam daqui em vez de `react-native-paper`.
 */
import type { ComponentProps } from 'react';
import { StyleSheet } from 'react-native';
import {
  Card as PaperCard,
  Chip as PaperChip,
  Dialog as PaperDialog,
  TextInput as PaperTextInput,
} from 'react-native-paper';

import { fontFamily } from '@/theme/fonts';
import { colors, radius } from '@/theme/tokens';

function BaseCard({ style, ...rest }: ComponentProps<typeof PaperCard>) {
  // O tipo do Paper separa o modo "elevated" dos outros; aqui passa-se tal como veio.
  return <PaperCard {...(rest as ComponentProps<typeof PaperCard>)} style={[styles.card, style]} />;
}

export const Card = Object.assign(BaseCard, {
  Content: PaperCard.Content,
  Actions: PaperCard.Actions,
  Title: PaperCard.Title,
});

function BaseDialog({ style, ...rest }: ComponentProps<typeof PaperDialog>) {
  return <PaperDialog {...rest} style={[styles.dialog, style]} />;
}

export const Dialog = Object.assign(BaseDialog, {
  Title: PaperDialog.Title,
  Content: PaperDialog.Content,
  ScrollArea: PaperDialog.ScrollArea,
  Actions: PaperDialog.Actions,
});

function BaseTextInput({ outlineStyle, ...rest }: ComponentProps<typeof PaperTextInput>) {
  return (
    <PaperTextInput
      outlineColor={colors.borderStrong}
      activeOutlineColor={colors.orange700}
      placeholderTextColor={colors.textMuted}
      {...rest}
      outlineStyle={[styles.input, outlineStyle]}
    />
  );
}

export const TextInput = Object.assign(BaseTextInput, { Icon: PaperTextInput.Icon, Affix: PaperTextInput.Affix });

/** Escolha ou filtro: contorno quando livre, marinho cheio quando escolhido. */
export function Chip({ selected, style, textStyle, mode: _mode, showSelectedOverlay: _overlay, ...rest }: ComponentProps<typeof PaperChip>) {
  const foreground = selected ? colors.white : colors.label;
  return (
    <PaperChip
      {...rest}
      mode="outlined"
      selected={selected}
      selectedColor={foreground}
      style={[styles.chip, selected && styles.chipSelected, style]}
      textStyle={[styles.chipText, { color: foreground }, textStyle]}
    />
  );
}

const styles = StyleSheet.create({
  card: { borderRadius: radius.md, borderColor: colors.border, backgroundColor: colors.white },
  dialog: { borderRadius: radius.lg, backgroundColor: colors.white },
  input: { borderRadius: radius.sm },
  chip: { borderRadius: radius.pill, borderColor: colors.borderStrong, backgroundColor: colors.white },
  chipSelected: { backgroundColor: colors.navy, borderColor: colors.navy },
  chipText: { fontFamily: fontFamily(500), fontWeight: '500', fontSize: 13 },
});
