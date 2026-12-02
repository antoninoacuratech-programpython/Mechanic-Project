import { StyleSheet, View } from 'react-native';
import { Text } from 'react-native-paper';

import { colors, radius, spacing, statusColors } from '@/theme/tokens';

/**
 * Link de convite devolvido pela API apenas em desenvolvimento (DEBUG), para
 * testar sem servidor de e-mail. Em produção a API nunca o envia.
 */
export function DevLinkNotice({ link }: { link: string }) {
  return (
    <View style={styles.box}>
      <Text variant="labelLarge" style={styles.title}>
        Modo de desenvolvimento — link do convite
      </Text>
      <Text selectable style={styles.link}>
        {link}
      </Text>
      <Text variant="bodySmall" style={styles.hint}>
        Em produção este link só é enviado por e-mail.
      </Text>
    </View>
  );
}

const styles = StyleSheet.create({
  box: {
    backgroundColor: statusColors.warning.background,
    borderRadius: radius.sm,
    padding: spacing.md,
    gap: spacing.xs,
  },
  title: { color: statusColors.warning.text },
  link: { color: colors.text, fontFamily: 'monospace' },
  hint: { color: colors.textMuted },
});
