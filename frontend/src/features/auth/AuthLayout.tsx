import type { ReactNode } from 'react';
import { Image, ScrollView, StyleSheet, useWindowDimensions, View } from 'react-native';
import { Text } from 'react-native-paper';
import { SafeAreaView } from 'react-native-safe-area-context';

import { BrandLogo } from '@/components/BrandLogo';
import { fontFamily } from '@/theme/fonts';
import { colors, loginGradient, radius, shadows, spacing } from '@/theme/tokens';

const ICON_WHITE = require('../../../assets/brand/icone-branco.png');
const AVATAR = 138;
const AVATAR_COMPACT = 92;
const BANDS = 24;

/**
 * Janelas baixas (portáteis a 100 % com escala do Windows de 125–150 %, ~600 px
 * úteis): o cartão encolhe para caber sem deslocamento.
 */
export function useCompactAuth(): boolean {
  const { height } = useWindowDimensions();
  return height < 820;
}

function hexToRgb(hex: string): [number, number, number] {
  const n = parseInt(hex.slice(1), 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}

/** Gradiente vertical do login (§2.4) em faixas, sem dependências nativas. */
function Gradient() {
  const [from, to] = [hexToRgb(loginGradient.from), hexToRgb(loginGradient.to)];
  return (
    <View style={styles.gradient} pointerEvents="none">
      {Array.from({ length: BANDS }, (_, i) => {
        const t = i / (BANDS - 1);
        const [r, g, b] = from.map((c, k) => Math.round(c + (to[k] - c) * t));
        return <View key={i} style={{ flex: 1, backgroundColor: `rgb(${r},${g},${b})` }} />;
      })}
    </View>
  );
}

interface AuthLayoutProps {
  title: string;
  subtitle?: string;
  /** O login não mostra título (o avatar da marca identifica o ecrã). */
  hideTitle?: boolean;
  children: ReactNode;
  /** Texto por baixo do formulário, dentro do cartão. */
  footer?: ReactNode;
}

/**
 * Ecrãs de acesso SysMach (GUIA-DE-ESTILO §7, protótipos 01 e 02): gradiente,
 * logótipo no canto, cartão branco de raio 32 com sombra longa e avatar
 * marinho com o ícone da marca.
 */
export function AuthLayout({ title, subtitle, hideTitle, children, footer }: AuthLayoutProps) {
  const { width } = useWindowDimensions();
  const narrow = width < 640;
  const compact = useCompactAuth();
  const avatar = compact ? AVATAR_COMPACT : AVATAR;
  const ring = avatar + (compact ? 28 : 42);
  return (
    <SafeAreaView style={styles.root} edges={['top', 'bottom']}>
      <Gradient />
      <ScrollView
        contentContainerStyle={[styles.scroll, compact && styles.scrollCompact, narrow && styles.scrollNarrow]}
        keyboardShouldPersistTaps="handled"
      >
        {/* Em ecrãs largos o logótipo fica no canto, fora do fluxo, para não empurrar o cartão. */}
        <View style={[styles.logo, !narrow && styles.logoCorner, compact && styles.logoCornerCompact, narrow && styles.logoNarrow]}>
          <BrandLogo onDark={false} />
        </View>

        <View style={[styles.center, { paddingTop: ring / 2 + (compact ? spacing.md : spacing.xxl) }]}>
          <View style={[styles.card, narrow && styles.cardNarrow]}>
            <View style={[styles.avatarRing, { top: -ring / 2, width: ring, height: ring, borderRadius: ring / 2 }]}>
              <View style={[styles.avatar, { width: avatar, height: avatar, borderRadius: avatar / 2 }]}>
                <Image
                  source={ICON_WHITE}
                  style={{ width: avatar * 0.6, height: avatar * 0.6 }}
                  resizeMode="contain"
                  accessibilityLabel="SysMach"
                />
              </View>
            </View>
            <View
              style={[
                styles.body,
                compact && styles.bodyCompact,
                narrow && styles.bodyNarrow,
                { paddingTop: ring / 2 + (compact ? 18 : 36) },
              ]}
            >
              <View style={hideTitle ? styles.srOnly : styles.heading}>
                <Text style={styles.title} accessibilityRole="header">
                  {title}
                </Text>
                {subtitle ? <Text style={styles.subtitle}>{subtitle}</Text> : null}
              </View>
              {children}
              {footer ? <View style={styles.footer}>{footer}</View> : null}
            </View>
          </View>
        </View>

        <Text style={[styles.legal, compact && styles.legalCompact]}>
          © {new Date().getFullYear()} SysMach · Gestão de oficinas
        </Text>
      </ScrollView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: loginGradient.to },
  gradient: { position: 'absolute', top: 0, right: 0, bottom: 0, left: 0 },
  scroll: { flexGrow: 1, paddingHorizontal: 56, paddingVertical: 40 },
  scrollCompact: { paddingVertical: spacing.md },
  scrollNarrow: { paddingHorizontal: spacing.lg, paddingVertical: spacing.xl },
  logo: { alignSelf: 'flex-start' },
  logoCorner: { position: 'absolute', top: 40, left: 56, zIndex: 1 },
  logoCornerCompact: { top: spacing.md, left: spacing.xl },
  logoNarrow: { alignSelf: 'center' },
  center: { flex: 1, justifyContent: 'center', alignItems: 'center' },
  card: {
    width: '100%',
    maxWidth: 520,
    backgroundColor: colors.white,
    borderRadius: radius.xl,
    ...shadows.login,
  },
  cardNarrow: { borderRadius: 24 },
  avatarRing: {
    position: 'absolute',
    alignSelf: 'center',
    backgroundColor: 'rgba(140,165,175,0.45)',
    alignItems: 'center',
    justifyContent: 'center',
  },
  avatar: { backgroundColor: colors.navy, alignItems: 'center', justifyContent: 'center' },
  body: { paddingHorizontal: 44, paddingBottom: 44, gap: 18 },
  bodyCompact: { paddingHorizontal: 36, paddingBottom: 24, gap: 12 },
  bodyNarrow: { paddingHorizontal: spacing.lg },
  heading: { gap: 4, alignItems: 'center' },
  srOnly: { position: 'absolute', width: 1, height: 1, overflow: 'hidden', opacity: 0 },
  title: { fontSize: 18, color: colors.navy900, fontFamily: fontFamily(600), fontWeight: '600', textAlign: 'center' },
  subtitle: { fontSize: 13, color: colors.textMuted, fontFamily: fontFamily(400), textAlign: 'center' },
  footer: { alignItems: 'center' },
  legal: { textAlign: 'center', fontSize: 12, color: colors.textMuted, marginTop: spacing.xxl },
  legalCompact: { marginTop: spacing.md },
});
