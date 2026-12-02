import { Image, StyleSheet, View } from 'react-native';
import { Text } from 'react-native-paper';

import { fontFamily } from '@/theme/fonts';
import { colors } from '@/theme/tokens';

const ICON_ORANGE = require('../../assets/brand/icone-laranja.png');

interface BrandLogoProps {
  /** Texto branco sobre a sidebar grafite; grafite sobre fundos claros. */
  onDark?: boolean;
  /** Mostra o slogan "GESTÃO DE OFICINAS". */
  slogan?: boolean;
  size?: number;
  /** Só o ícone (sidebar recolhida). */
  iconOnly?: boolean;
}

/**
 * Logótipo SysMach (GUIA-DE-ESTILO.md §1.1): ícone 40 px + "Sys" (400)
 * "Mach" (700) sem espaço + slogan laranja em maiúsculas espaçadas.
 */
export function BrandLogo({ onDark = true, slogan = true, size = 40, iconOnly }: BrandLogoProps) {
  const color = onDark ? colors.white : colors.navy900;
  if (iconOnly) {
    return (
      <Image
        source={ICON_ORANGE}
        style={{ width: size, height: size }}
        resizeMode="contain"
        accessibilityLabel="SysMach"
      />
    );
  }
  return (
    <View style={styles.row} accessibilityRole="header" accessibilityLabel="SysMach — Gestão de oficinas">
      <Image source={ICON_ORANGE} style={{ width: size, height: size }} resizeMode="contain" />
      <View>
        <Text style={[styles.name, { color, fontSize: size * 0.55 }]}>
          Sys<Text style={[styles.bold, { color, fontSize: size * 0.55 }]}>Mach</Text>
        </Text>
        {slogan ? <Text style={styles.slogan}>Gestão de oficinas</Text> : null}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  row: { flexDirection: 'row', alignItems: 'center', gap: 12 },
  name: { fontFamily: fontFamily(400), fontWeight: '400', lineHeight: 28 },
  bold: { fontFamily: fontFamily(700), fontWeight: '700' },
  slogan: {
    color: colors.orange500,
    fontFamily: fontFamily(500),
    fontWeight: '500',
    fontSize: 8.5,
    letterSpacing: 2.7,
    textTransform: 'uppercase',
  },
});
