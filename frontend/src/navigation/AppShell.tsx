/**
 * Estrutura da aplicação autenticada — SysMach:
 * - ≥ 1200 px: sidebar grafite de 232 px (logo, utilizador, menu por grupos);
 * - 1024–1199 px: sidebar recolhida de 80 px (só ícones);
 * - < 1024 px: barra superior grafite com menu deslizante.
 * Os itens visíveis dependem das permissões da sessão (só experiência:
 * o backend recusa sempre o que o perfil não pode fazer).
 */
import FontAwesome6 from '@expo/vector-icons/FontAwesome6';
import { type Href, usePathname, useRouter } from 'expo-router';
import { type ReactNode, useState } from 'react';
import { Pressable, ScrollView, StyleSheet, useWindowDimensions, View } from 'react-native';
import { Text } from 'react-native-paper';
import { SafeAreaView } from 'react-native-safe-area-context';

import { BrandLogo } from '@/components/BrandLogo';
import { IconButton } from '@/components/IconButton';
import { useAuth } from '@/contexts/AuthContext';
import { fontFamily } from '@/theme/fonts';
import { faName } from '@/theme/icons';
import { colors, layout, radius, spacing } from '@/theme/tokens';

/** Grupo do menu (título da secção); a ordem segue a ordem dos itens. */
export type NavGroup = string;

export interface NavItem {
  href: Href;
  path: string;
  label: string;
  /** Nome de ícone (FA6 ou do mapa de ícones). */
  icon: string;
  group: NavGroup;
}

interface AppShellProps {
  items: NavItem[];
  /** Linha por baixo do nome (perfil e oficina). */
  context: string;
  children: ReactNode;
}

function NavIcon({ name, color }: { name: string; color: string }) {
  // Caixa de largura fixa: os ícones têm larguras diferentes e desalinhavam os textos.
  return (
    <View style={styles.itemIcon}>
      <FontAwesome6 name={faName(name) ?? 'circle'} size={15} color={color} solid />
    </View>
  );
}

function NavList({ items, collapsed, onNavigate }: { items: NavItem[]; collapsed?: boolean; onNavigate?: () => void }) {
  const pathname = usePathname();
  const router = useRouter();
  return (
    <View style={styles.nav}>
      {[...new Set(items.map((item) => item.group))].map((group) => {
        const groupItems = items.filter((item) => item.group === group);
        if (groupItems.length === 0) return null;
        return (
          <View key={group} style={styles.group}>
            {collapsed ? <View style={styles.groupDivider} /> : <Text style={styles.groupLabel}>{group}</Text>}
            {groupItems.map((item) => {
              const active = pathname === item.path || pathname.startsWith(`${item.path}/`);
              return (
                <Pressable
                  key={item.path}
                  accessibilityRole="link"
                  accessibilityLabel={item.label}
                  accessibilityState={{ selected: active }}
                  onPress={() => {
                    router.navigate(item.href);
                    onNavigate?.();
                  }}
                  style={(state) => [
                    styles.item,
                    // No menu deslizante mantém-se a altura para toque.
                    onNavigate && styles.itemTouch,
                    collapsed && styles.itemCollapsed,
                    // `hovered` só existe na Web (react-native-web).
                    (active || (state as { hovered?: boolean }).hovered) && styles.itemActive,
                  ]}
                >
                  <NavIcon name={item.icon} color={colors.orange500} />
                  {collapsed ? null : (
                    <Text style={[styles.itemLabel, active && styles.itemLabelActive]} numberOfLines={1}>
                      {item.label}
                    </Text>
                  )}
                </Pressable>
              );
            })}
          </View>
        );
      })}
    </View>
  );
}

function UserBlock({ context, collapsed }: { context: string; collapsed?: boolean }) {
  const { session, logout } = useAuth();
  const router = useRouter();
  const firstName = session?.user.first_name || session?.user.full_name?.split(' ')[0] || '';
  return (
    <View style={[styles.user, collapsed && styles.userCollapsed]}>
      <Pressable
        accessibilityRole="link"
        accessibilityLabel="A minha conta"
        onPress={() => router.navigate('/account')}
        style={styles.avatar}
      >
        <FontAwesome6 name="user" size={16} color={colors.white} solid />
      </Pressable>
      {collapsed ? null : (
        <View style={styles.userText}>
          <Text style={styles.hello} numberOfLines={1}>
            {firstName}
          </Text>
          <Text style={styles.role} numberOfLines={2}>
            {context}
          </Text>
        </View>
      )}
      <IconButton
        icon="logout"
        size={18}
        iconColor={colors.white}
        style={styles.logout}
        accessibilityLabel="Terminar sessão"
        onPress={() => void logout()}
      />
    </View>
  );
}

export function AppShell({ items, context, children }: AppShellProps) {
  const { width } = useWindowDimensions();
  const [menuOpen, setMenuOpen] = useState(false);

  if (width >= 1024) {
    const collapsed = width < 1200;
    return (
      <View style={styles.root}>
        <SafeAreaView
          style={[styles.sidebar, { width: collapsed ? layout.sidebarCollapsed : layout.sidebarWidth }]}
          edges={['top', 'bottom', 'left']}
        >
          <ScrollView contentContainerStyle={styles.sidebarScroll}>
            <View style={[styles.logo, collapsed && styles.logoCollapsed]}>
              {collapsed ? <BrandLogo slogan={false} size={36} onDark iconOnly /> : <BrandLogo size={34} />}
            </View>
            <UserBlock context={context} collapsed={collapsed} />
            <View style={styles.divider} />
            <NavList items={items} collapsed={collapsed} />
          </ScrollView>
        </SafeAreaView>
        <View style={styles.main}>{children}</View>
      </View>
    );
  }

  return (
    <SafeAreaView style={styles.mobileRoot} edges={['top']}>
      <View style={styles.topBar}>
        <IconButton
          icon={menuOpen ? 'close' : 'menu'}
          iconColor={colors.orange500}
          accessibilityLabel={menuOpen ? 'Fechar menu' : 'Abrir menu'}
          onPress={() => setMenuOpen((open) => !open)}
        />
        <BrandLogo slogan={false} size={30} />
      </View>
      <View style={styles.main}>
        {children}
        {menuOpen ? (
          <ScrollView style={styles.drawer} contentContainerStyle={styles.sidebarScroll}>
            <UserBlock context={context} />
            <View style={styles.divider} />
            <NavList items={items} onNavigate={() => setMenuOpen(false)} />
          </ScrollView>
        ) : null}
      </View>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, flexDirection: 'row', backgroundColor: colors.background },
  sidebar: { backgroundColor: colors.navy900 },
  sidebarScroll: { flexGrow: 1, paddingBottom: spacing.xl },
  logo: { height: 68, justifyContent: 'center', paddingHorizontal: spacing.lg },
  logoCollapsed: { paddingHorizontal: 0, alignItems: 'center' },
  main: { flex: 1 },

  user: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
    paddingBottom: spacing.md,
    paddingLeft: spacing.lg,
    paddingRight: spacing.sm,
  },
  userCollapsed: { flexDirection: 'column', gap: spacing.xs, paddingLeft: 0, paddingRight: 0 },
  userText: { flex: 1, minWidth: 0 },
  avatar: {
    width: 36,
    height: 36,
    borderRadius: 18,
    backgroundColor: colors.orange500,
    alignItems: 'center',
    justifyContent: 'center',
  },
  hello: { color: colors.white, fontSize: 14, fontFamily: fontFamily(500), fontWeight: '500' },
  role: {
    color: colors.orange500,
    fontSize: 9,
    letterSpacing: 1,
    textTransform: 'uppercase',
    fontFamily: fontFamily(600),
    fontWeight: '600',
  },
  logout: { margin: 0, opacity: 0.75 },
  divider: { height: 1, backgroundColor: 'rgba(255,255,255,0.25)', marginHorizontal: spacing.lg, marginBottom: spacing.sm },

  nav: { paddingHorizontal: spacing.sm, gap: spacing.sm, flexGrow: 1 },
  group: { gap: 1 },
  groupLabel: {
    color: 'rgba(255,255,255,0.45)',
    fontSize: 10,
    letterSpacing: 2,
    textTransform: 'uppercase',
    paddingHorizontal: spacing.sm,
    paddingVertical: spacing.xs,
    fontFamily: fontFamily(500),
  },
  groupDivider: { height: 1, backgroundColor: 'rgba(255,255,255,0.12)', marginVertical: spacing.sm },
  item: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
    paddingVertical: 6,
    paddingHorizontal: spacing.sm,
    borderRadius: radius.md,
  },
  itemTouch: { minHeight: 44 },
  itemIcon: { width: 20, alignItems: 'center' },
  itemCollapsed: { justifyContent: 'center', paddingHorizontal: 0 },
  itemActive: { backgroundColor: colors.navy700 },
  itemLabel: { color: colors.white, fontSize: 14, fontFamily: fontFamily(400) },
  itemLabelActive: { color: colors.orange500, fontFamily: fontFamily(500), fontWeight: '500' },

  mobileRoot: { flex: 1, backgroundColor: colors.navy900 },
  topBar: { flexDirection: 'row', alignItems: 'center', paddingRight: spacing.lg, height: 60 },
  drawer: {
    position: 'absolute',
    top: 0,
    left: 0,
    right: 0,
    bottom: 0,
    backgroundColor: colors.navy900,
    paddingTop: spacing.md,
  },
});
