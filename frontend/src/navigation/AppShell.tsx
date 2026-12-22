/**
 * Estrutura da aplicação autenticada — SysMach:
 * - ≥ 1200 px: sidebar grafite de 232 px (logo, menu por grupos, utilizador ao fundo);
 * - 1024–1199 px: sidebar recolhida de 80 px (só ícones);
 * - < 1024 px: barra superior grafite com menu deslizante.
 * Os itens visíveis dependem das permissões da sessão (só experiência:
 * o backend recusa sempre o que o perfil não pode fazer).
 */
import FontAwesome6 from '@expo/vector-icons/FontAwesome6';
import { type Href, usePathname, useRouter } from 'expo-router';
import { type ReactNode, useState } from 'react';
import { Pressable, ScrollView, StyleSheet, useWindowDimensions, View, type ViewStyle } from 'react-native';
import { Text } from 'react-native-paper';
import { SafeAreaView } from 'react-native-safe-area-context';

import { Avatar } from '@/components/Avatar';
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

/** Barra de deslocamento discreta sobre o fundo escuro (só Web; ignorado no telemóvel). */
const THIN_SCROLLBAR = { scrollbarWidth: 'thin', scrollbarColor: `${colors.navy700} transparent` } as ViewStyle;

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
                    (state as { hovered?: boolean }).hovered && styles.itemHover,
                    active && styles.itemActive,
                  ]}
                >
                  <NavIcon name={item.icon} color={active ? colors.orange500 : colors.onDarkMuted} />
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
  const name = session?.user.full_name || session?.user.first_name || '';
  return (
    <View style={[styles.user, collapsed && styles.userCollapsed]}>
      <Pressable
        accessibilityRole="link"
        accessibilityLabel="A minha conta"
        onPress={() => router.navigate('/account')}
      >
        <Avatar name={name} onDark />
      </Pressable>
      {collapsed ? null : (
        <View style={styles.userText}>
          <Text style={styles.hello} numberOfLines={1}>
            {name}
          </Text>
          <Text style={styles.role} numberOfLines={1}>
            {context}
          </Text>
        </View>
      )}
      <IconButton
        icon="logout"
        size={18}
        iconColor={colors.onDarkMuted}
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
          <View style={[styles.logo, collapsed && styles.logoCollapsed]}>
            {collapsed ? <BrandLogo slogan={false} size={36} onDark iconOnly /> : <BrandLogo size={34} />}
          </View>
          <ScrollView style={[styles.menu, THIN_SCROLLBAR]} contentContainerStyle={styles.sidebarScroll}>
            <NavList items={items} collapsed={collapsed} />
          </ScrollView>
          <UserBlock context={context} collapsed={collapsed} />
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
          iconColor={colors.white}
          accessibilityLabel={menuOpen ? 'Fechar menu' : 'Abrir menu'}
          onPress={() => setMenuOpen((open) => !open)}
        />
        <BrandLogo slogan={false} size={30} />
      </View>
      <View style={styles.main}>
        {children}
        {menuOpen ? (
          <View style={styles.drawer}>
            <ScrollView style={[styles.menu, THIN_SCROLLBAR]} contentContainerStyle={styles.sidebarScroll}>
              <NavList items={items} onNavigate={() => setMenuOpen(false)} />
            </ScrollView>
            <UserBlock context={context} />
          </View>
        ) : null}
      </View>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, flexDirection: 'row', backgroundColor: colors.background },
  sidebar: { backgroundColor: colors.navy900 },
  menu: { flex: 1 },
  sidebarScroll: { flexGrow: 1, paddingTop: spacing.xs, paddingBottom: spacing.lg },
  logo: { height: 68, justifyContent: 'center', paddingHorizontal: spacing.lg },
  logoCollapsed: { paddingHorizontal: 0, alignItems: 'center' },
  main: { flex: 1 },

  user: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
    paddingVertical: spacing.md,
    borderTopWidth: 1,
    borderTopColor: colors.navy700,
    paddingLeft: spacing.lg,
    paddingRight: spacing.sm,
  },
  userCollapsed: { flexDirection: 'column', gap: spacing.xs, paddingLeft: 0, paddingRight: 0 },
  userText: { flex: 1, minWidth: 0 },
  hello: { color: colors.white, fontSize: 13, fontFamily: fontFamily(500), fontWeight: '500' },
  role: {
    color: colors.onDarkMuted,
    fontSize: 12,
    lineHeight: 16,
  },
  logout: { margin: 0 },

  nav: { paddingHorizontal: spacing.sm, gap: spacing.md, flexGrow: 1 },
  group: { gap: 1 },
  groupLabel: {
    color: colors.onDarkMuted,
    fontSize: 11,
    paddingHorizontal: 10,
    paddingVertical: 2,
    fontFamily: fontFamily(500),
  },
  groupDivider: { height: 1, backgroundColor: colors.navy700, marginVertical: spacing.sm },
  item: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
    paddingVertical: 6,
    paddingHorizontal: 10,
    borderRadius: radius.sm,
  },
  itemTouch: { minHeight: 44 },
  itemIcon: { width: 20, alignItems: 'center' },
  itemCollapsed: { justifyContent: 'center', paddingHorizontal: 0 },
  itemHover: { backgroundColor: colors.navy800 },
  itemActive: { backgroundColor: colors.navy700 },
  itemLabel: { color: colors.onDark, fontSize: 13.5, lineHeight: 20, fontFamily: fontFamily(400) },
  itemLabelActive: { color: colors.white, fontFamily: fontFamily(500), fontWeight: '500' },

  mobileRoot: { flex: 1, backgroundColor: colors.navy900 },
  topBar: { flexDirection: 'row', alignItems: 'center', paddingRight: spacing.lg, height: 60 },
  drawer: {
    position: 'absolute',
    top: 0,
    left: 0,
    right: 0,
    bottom: 0,
    backgroundColor: colors.navy900,
    paddingTop: spacing.sm,
  },
});
