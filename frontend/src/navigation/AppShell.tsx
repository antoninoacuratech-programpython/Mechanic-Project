/**
 * Estrutura da aplicação autenticada — SysMach (GUIA-DE-ESTILO.md §3):
 * - ≥ 1200 px: sidebar grafite de 280 px (logo, utilizador, menu por grupos, plano);
 * - 1024–1199 px: sidebar recolhida de 80 px (só ícones);
 * - < 1024 px: barra superior grafite com menu deslizante.
 * Os itens visíveis dependem das permissões da sessão (só experiência:
 * o backend recusa sempre o que o perfil não pode fazer).
 */
import FontAwesome6 from '@expo/vector-icons/FontAwesome6';
import { type Href, usePathname, useRouter } from 'expo-router';
import { type ReactNode, useState } from 'react';
import { Pressable, ScrollView, StyleSheet, useWindowDimensions, View } from 'react-native';
import { IconButton, Text } from 'react-native-paper';
import { SafeAreaView } from 'react-native-safe-area-context';

import { BrandLogo } from '@/components/BrandLogo';
import { useAuth, usePermission } from '@/contexts/AuthContext';
import { useCompanySubscription } from '@/features/company/queries';
import { fontFamily } from '@/theme/fonts';
import { faName } from '@/theme/icons';
import { colors, layout, radius, spacing } from '@/theme/tokens';

export type NavGroup = 'Principal' | 'Cadastros' | 'Gestão';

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
  /** Linha por baixo do nome (empresa e perfil). */
  context: string;
  children: ReactNode;
}

const GROUPS: NavGroup[] = ['Principal', 'Cadastros', 'Gestão'];

function NavIcon({ name, color }: { name: string; color: string }) {
  return <FontAwesome6 name={faName(name) ?? 'circle'} size={16} color={color} solid />;
}

function NavList({ items, collapsed, onNavigate }: { items: NavItem[]; collapsed?: boolean; onNavigate?: () => void }) {
  const pathname = usePathname();
  const router = useRouter();
  return (
    <View style={styles.nav}>
      {GROUPS.map((group) => {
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
        style={[styles.avatar, collapsed && styles.avatarSmall]}
      >
        <FontAwesome6 name="user" size={collapsed ? 18 : 28} color={colors.white} solid />
      </Pressable>
      {collapsed ? null : (
        <>
          <Text style={styles.hello} numberOfLines={1}>
            Olá, {firstName}!
          </Text>
          <Text style={styles.role} numberOfLines={2}>
            {context}
          </Text>
        </>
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

/** Cartão do plano (rodapé da sidebar): utilizadores usados do limite. */
function PlanCard() {
  const allowed = usePermission('subscription.view');
  const subscription = useCompanySubscription(allowed);
  if (!allowed || !subscription.data) return null;
  const { plan, usage } = subscription.data;
  const used = usage.max_users;
  const maximum = plan.max_users;
  const ratio = maximum ? Math.min(1, used / maximum) : 0;
  return (
    <View style={styles.plan}>
      <Text style={styles.planText} numberOfLines={1}>
        <Text style={styles.planName}>Plano {plan.name}</Text>
        {maximum ? ` · ${used} de ${maximum} utilizadores` : ` · ${used} utilizadores`}
      </Text>
      {maximum ? (
        <View style={styles.track}>
          <View style={[styles.fill, { width: `${ratio * 100}%` }]} />
        </View>
      ) : null}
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
              {collapsed ? <BrandLogo slogan={false} size={36} onDark iconOnly /> : <BrandLogo />}
            </View>
            <UserBlock context={context} collapsed={collapsed} />
            <View style={[styles.divider, collapsed && styles.dividerCollapsed]} />
            <NavList items={items} collapsed={collapsed} />
            {collapsed ? null : <PlanCard />}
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
            <PlanCard />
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
  logo: { height: layout.topbarHeight, justifyContent: 'center', paddingHorizontal: 36 },
  logoCollapsed: { paddingHorizontal: 0, alignItems: 'center' },
  main: { flex: 1 },

  user: { alignItems: 'center', paddingTop: spacing.sm, paddingBottom: spacing.lg, paddingHorizontal: spacing.lg },
  userCollapsed: { paddingHorizontal: 0 },
  avatar: {
    width: 64,
    height: 64,
    borderRadius: 32,
    backgroundColor: colors.orange500,
    alignItems: 'center',
    justifyContent: 'center',
    marginBottom: spacing.sm,
  },
  avatarSmall: { width: 40, height: 40, borderRadius: 20 },
  hello: { color: colors.white, fontSize: 17, fontFamily: fontFamily(500), fontWeight: '500' },
  role: {
    color: colors.orange500,
    fontSize: 9,
    letterSpacing: 1.2,
    textTransform: 'uppercase',
    textAlign: 'center',
    fontFamily: fontFamily(600),
    fontWeight: '600',
    marginTop: 2,
  },
  logout: { margin: 0, marginTop: spacing.xs, opacity: 0.75 },
  divider: { height: 1, backgroundColor: 'rgba(255,255,255,0.25)', marginHorizontal: 36, marginBottom: spacing.md },
  dividerCollapsed: { marginHorizontal: spacing.lg },

  nav: { paddingHorizontal: spacing.xl, gap: spacing.md, flexGrow: 1 },
  group: { gap: 2 },
  groupLabel: {
    color: 'rgba(255,255,255,0.45)',
    fontSize: 10,
    letterSpacing: 2,
    textTransform: 'uppercase',
    paddingHorizontal: spacing.lg,
    paddingVertical: spacing.sm,
    fontFamily: fontFamily(500),
  },
  groupDivider: { height: 1, backgroundColor: 'rgba(255,255,255,0.12)', marginVertical: spacing.sm },
  item: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 14,
    paddingVertical: 9,
    paddingHorizontal: spacing.lg,
    borderRadius: radius.lg,
  },
  itemCollapsed: { justifyContent: 'center', paddingHorizontal: 0 },
  itemActive: { backgroundColor: colors.navy700 },
  itemLabel: { color: colors.white, fontSize: 14, fontFamily: fontFamily(400) },
  itemLabelActive: { color: colors.orange500, fontFamily: fontFamily(500), fontWeight: '500' },

  plan: {
    marginTop: spacing.xl,
    marginHorizontal: spacing.xl,
    backgroundColor: colors.navy700,
    borderRadius: radius.lg,
    padding: spacing.lg,
    gap: spacing.sm,
  },
  planText: { color: colors.white, fontSize: 12, fontFamily: fontFamily(500) },
  planName: { color: colors.orange500, fontSize: 12, fontFamily: fontFamily(600), fontWeight: '600' },
  track: { height: 6, borderRadius: 3, backgroundColor: 'rgba(255,255,255,0.15)', overflow: 'hidden' },
  fill: { height: 6, borderRadius: 3, backgroundColor: colors.orange500 },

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
