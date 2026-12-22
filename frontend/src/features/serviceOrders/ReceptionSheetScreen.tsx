import { Redirect, useLocalSearchParams, useRouter } from 'expo-router';
import { useEffect, useState } from 'react';
import { Platform, ScrollView, StyleSheet, View } from 'react-native';
import { Text } from 'react-native-paper';

import { Button } from '@/components/Button';
import { FullScreenLoading } from '@/components/FullScreenLoading';
import { QueryState } from '@/components/QueryState';
import { useAuth } from '@/contexts/AuthContext';
import { useOficina } from '@/features/company/queries';
import { colors, spacing } from '@/theme/tokens';
import type { ServiceOrderDetail } from '@/types/api';
import { formatDateTime } from '@/utils/format';

import { useOrder } from './queries';
import { ReceptionPhotoTile } from './ReceptionSection';

/** `nativeID` do conteúdo a imprimir (ver PRINT_CSS). */
export const PRINT_PAGE_ID = 'print-page';

/**
 * A aplicação ocupa a altura do ecrã e faz scroll por dentro; no papel isso
 * cortava tudo depois da primeira folha. Ao imprimir, os contentores crescem.
 */
const PRINT_CSS = `@media print {
  html, body, #root, #root div:has(#${PRINT_PAGE_ID}) {
    display: block !important;
    position: static !important;
    height: auto !important;
    max-height: none !important;
    overflow: visible !important;
  }
  #${PRINT_PAGE_ID} [role="row"] { break-inside: avoid; }
}`;

/** Prepara a página para impressão e esconde a barra de acções enquanto o browser imprime. */
export function usePrinting() {
  const [printing, setPrinting] = useState(false);
  useEffect(() => {
    if (Platform.OS !== 'web') return;
    const before = () => setPrinting(true);
    const after = () => setPrinting(false);
    const css = document.createElement('style');
    css.textContent = PRINT_CSS;
    document.head.appendChild(css);
    window.addEventListener('beforeprint', before);
    window.addEventListener('afterprint', after);
    return () => {
      css.remove();
      window.removeEventListener('beforeprint', before);
      window.removeEventListener('afterprint', after);
    };
  }, []);
  return printing;
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <View style={styles.kv}>
      <Text style={styles.kvLabel}>{label}</Text>
      <Text style={styles.kvValue}>{value || '—'}</Text>
    </View>
  );
}

function Block({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <View style={styles.block}>
      <Text style={styles.blockTitle}>{title}</Text>
      {children}
    </View>
  );
}

function Sheet({ order }: { order: ServiceOrderDetail }) {
  const oficina = useOficina();
  const o = oficina.data;
  return (
    <View nativeID={PRINT_PAGE_ID} style={styles.page}>
      <View style={styles.header}>
        <View style={styles.grow}>
          <Text style={styles.company}>{o?.legal_name || o?.name || 'Oficina'}</Text>
          {o ? (
            <Text style={styles.small}>
              {[o.address, o.city, o.province].filter(Boolean).join(', ')}
              {o.nif ? ` · NIF ${o.nif}` : ''}
              {o.phone ? ` · ${o.phone}` : ''}
            </Text>
          ) : null}
        </View>
        <View style={styles.headerRight}>
          <Text style={styles.title}>Ficha de recepção</Text>
          <Text style={styles.number}>{order.number}</Text>
          <Text style={styles.small}>Entrada: {formatDateTime(order.received_at)}</Text>
        </View>
      </View>

      <View style={styles.columns}>
        <Block title="Cliente">
          <Row label="Nome" value={order.customer.name} />
          <Row label="Telefone" value={order.customer.phone} />
          <Row label="NIF" value={order.customer.nif} />
        </Block>
        <Block title="Veículo">
          <Row label="Matrícula" value={order.vehicle.plate} />
          <Row label="Marca / modelo" value={`${order.vehicle.make} ${order.vehicle.model}`} />
          <Row label="Quilometragem" value={`${order.mileage_in.toLocaleString('pt-PT')} km`} />
          <Row label="Combustível" value={order.fuel_level_label} />
        </Block>
      </View>

      <Block title="Reclamação do cliente">
        <Text>{order.customer_complaint || '—'}</Text>
      </Block>
      <Block title="Estado do veículo à entrada">
        <Text>{order.condition_notes || '—'}</Text>
      </Block>
      <Block title="Objectos deixados no veículo">
        <Text>{order.belongings || '—'}</Text>
      </Block>

      {order.reception_photos.length ? (
        <Block title={`Fotografias (${order.reception_photos.length})`}>
          <View style={styles.photos}>
            {order.reception_photos.map((photo) => (
              <ReceptionPhotoTile key={photo.id} photo={photo} size={160} />
            ))}
          </View>
        </Block>
      ) : null}

      <Text style={styles.small}>
        {order.reception_validated_at
          ? `Recepção validada${order.reception_validated_by ? ` por ${order.reception_validated_by}` : ''} em ${formatDateTime(order.reception_validated_at)}.`
          : 'Recepção ainda não validada (rascunho).'}
      </Text>
      <Text style={styles.small}>
        O cliente confirma o estado do veículo descrito acima e autoriza a oficina a efectuar o diagnóstico. Os trabalhos só
        começam depois da aprovação do orçamento.
      </Text>

      <View style={styles.signatures}>
        {['Assinatura do cliente', 'Assinatura do recepcionista'].map((label) => (
          <View key={label} style={styles.signature}>
            <View style={styles.signatureLine} />
            <Text style={styles.small}>{label}</Text>
          </View>
        ))}
      </View>
    </View>
  );
}

/** Ficha de recepção para imprimir (fora da estrutura com menu, para sair limpa no papel). */
export function ReceptionSheetScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const router = useRouter();
  const { status } = useAuth();
  const printing = usePrinting();
  const order = useOrder(id ?? '');

  if (status === 'loading') return <FullScreenLoading />;
  if (status !== 'signedIn') return <Redirect href="/login" />;

  return (
    <ScrollView style={styles.screen} contentContainerStyle={styles.content}>
      {!printing ? (
        <View style={styles.toolbar}>
          <Button mode="outlined" icon="arrow-left" onPress={() => (router.canGoBack() ? router.back() : router.replace(`/orders/${id}`))}>
            Voltar
          </Button>
          <Button mode="contained" icon="printer" onPress={() => Platform.OS === 'web' && window.print()}>
            Imprimir
          </Button>
        </View>
      ) : null}
      <QueryState query={order} loadingMessage="A preparar a ficha…">
        {(data) => <Sheet order={data} />}
      </QueryState>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: colors.white },
  content: { padding: spacing.lg, alignItems: 'center' },
  toolbar: { flexDirection: 'row', gap: spacing.sm, justifyContent: 'flex-end', width: '100%', maxWidth: 800, marginBottom: spacing.md },
  page: { width: '100%', maxWidth: 800, gap: spacing.md },
  header: {
    flexDirection: 'row',
    gap: spacing.md,
    borderBottomWidth: 2,
    borderBottomColor: colors.navy,
    paddingBottom: spacing.sm,
  },
  headerRight: { alignItems: 'flex-end' },
  company: { fontSize: 18, fontWeight: '700', color: colors.navy },
  title: { fontSize: 16, fontWeight: '700', textTransform: 'uppercase', letterSpacing: 1 },
  number: { fontSize: 20, fontWeight: '700' },
  small: { fontSize: 11, color: colors.textMuted },
  columns: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.md },
  block: { flexGrow: 1, flexBasis: 300, gap: 4, borderWidth: 1, borderColor: colors.border, borderRadius: 4, padding: spacing.sm },
  blockTitle: { fontSize: 11, fontWeight: '700', textTransform: 'uppercase', color: colors.navy, letterSpacing: 0.5 },
  kv: { flexDirection: 'row', gap: spacing.sm },
  kvLabel: { width: 120, color: colors.textMuted, fontSize: 12 },
  kvValue: { flex: 1, fontSize: 13 },
  photos: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm },
  signatures: { flexDirection: 'row', gap: spacing.xl, marginTop: spacing.xl },
  signature: { flex: 1, gap: 4 },
  signatureLine: { borderBottomWidth: 1, borderBottomColor: colors.text, height: 40 },
  grow: { flex: 1 },
});
