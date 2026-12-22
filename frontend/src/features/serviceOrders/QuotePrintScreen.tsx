import { useLocalSearchParams } from 'expo-router';
import { StyleSheet, View } from 'react-native';
import { Text } from 'react-native-paper';

import { QueryState } from '@/components/QueryState';
import { PrintFrame } from '@/features/billing/PrintScreens';
import { useOficina } from '@/features/company/queries';
import { colors, spacing } from '@/theme/tokens';
import type { QuoteDetail } from '@/types/api';
import { formatDate } from '@/utils/format';

import { LinesTable } from './LinesTable';
import { useQuote } from './queries';

function Sheet({ quote }: { quote: QuoteDetail }) {
  const o = useOficina().data;
  const decided = quote.status === 'APROVADO' || quote.status === 'REJEITADO';
  return (
    <View style={styles.page}>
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
          <Text style={styles.title}>Orçamento</Text>
          <Text style={styles.number}>{quote.number}</Text>
          <Text style={styles.small}>
            {quote.revision > 1 ? `Revisão ${quote.revision} · ` : ''}
            {formatDate(quote.created_at)} · {quote.status_label}
          </Text>
          <Text style={styles.small}>Válido até {formatDate(quote.valid_until)}</Text>
        </View>
      </View>

      <View style={styles.columns}>
        <View style={styles.block}>
          <Text style={styles.blockTitle}>Cliente</Text>
          <Text style={styles.strong}>{quote.customer.name}</Text>
          {quote.customer.phone ? <Text style={styles.small}>{quote.customer.phone}</Text> : null}
          {quote.customer.nif ? <Text style={styles.small}>NIF {quote.customer.nif}</Text> : null}
        </View>
        <View style={styles.block}>
          <Text style={styles.blockTitle}>Veículo</Text>
          <Text style={styles.strong}>{quote.vehicle.plate}</Text>
          <Text style={styles.small}>
            {quote.vehicle.make} {quote.vehicle.model}
          </Text>
          {quote.service_order_number ? <Text style={styles.small}>OS {quote.service_order_number}</Text> : null}
        </View>
      </View>

      <LinesTable lines={quote.items} totals={quote} />

      {quote.notes ? (
        <View style={styles.notes}>
          <Text style={styles.blockTitle}>Notas</Text>
          <Text>{quote.notes}</Text>
        </View>
      ) : null}

      {decided && quote.decided_at ? (
        <Text style={styles.small}>
          {quote.status_label} em {formatDate(quote.decided_at)}
          {quote.decided_by_name ? ` por ${quote.decided_by_name}` : ''}
          {quote.decision_channel_label ? ` (${quote.decision_channel_label})` : ''}.
        </Text>
      ) : null}

      <View style={styles.signatures}>
        {['Assinatura do cliente', 'Pela oficina'].map((label) => (
          <View key={label} style={styles.signature}>
            <View style={styles.signatureLine} />
            <Text style={styles.small}>{label}</Text>
          </View>
        ))}
      </View>
      <Text style={styles.notice}>
        Documento interno, não fiscal. A factura é emitida no software de facturação certificado da oficina.
      </Text>
    </View>
  );
}

/** Orçamento para imprimir e entregar ao cliente. */
export function QuotePrintScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const quote = useQuote(id ?? '');
  return (
    <PrintFrame back={`/quotes/${id}`} permission="quotes.view">
      <QueryState query={quote} loadingMessage="A preparar o orçamento…">
        {(data) => <Sheet quote={data} />}
      </QueryState>
    </PrintFrame>
  );
}

const styles = StyleSheet.create({
  page: { width: '100%', maxWidth: 800, gap: spacing.md },
  header: { flexDirection: 'row', gap: spacing.md, borderBottomWidth: 2, borderBottomColor: colors.navy, paddingBottom: spacing.sm },
  headerRight: { alignItems: 'flex-end' },
  company: { fontSize: 18, fontWeight: '700', color: colors.navy },
  title: { fontSize: 16, fontWeight: '700', textTransform: 'uppercase', letterSpacing: 1 },
  number: { fontSize: 20, fontWeight: '700' },
  small: { fontSize: 11, color: colors.textMuted },
  strong: { fontWeight: '700' },
  columns: { flexDirection: 'row', gap: spacing.md },
  block: { flex: 1, gap: 4, borderWidth: 1, borderColor: colors.border, borderRadius: 4, padding: spacing.sm },
  notes: { gap: 4, borderWidth: 1, borderColor: colors.border, borderRadius: 4, padding: spacing.sm },
  blockTitle: { fontSize: 11, fontWeight: '700', textTransform: 'uppercase', color: colors.navy, letterSpacing: 0.5 },
  signatures: { flexDirection: 'row', gap: spacing.xl, marginTop: spacing.xl },
  signature: { flex: 1, gap: 4 },
  signatureLine: { borderBottomWidth: 1, borderBottomColor: colors.text, height: 40 },
  notice: { fontSize: 11, color: colors.textMuted, fontStyle: 'italic', borderTopWidth: 1, borderTopColor: colors.border, paddingTop: spacing.sm },
  grow: { flex: 1 },
});
