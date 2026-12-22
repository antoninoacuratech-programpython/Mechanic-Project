import { useLocalSearchParams, useRouter } from 'expo-router';
import { useEffect, useMemo, useState } from 'react';
import { Image, Platform, StyleSheet, View } from 'react-native';
import { ActivityIndicator, Switch, Text } from 'react-native-paper';

import { Card, Chip, TextInput } from '@/components/paper';
import { Button } from '@/components/Button';

import { ConfirmDialog } from '@/components/ConfirmDialog';
import { IconButton } from '@/components/IconButton';
import { PageHeader } from '@/components/PageHeader';
import { QueryState } from '@/components/QueryState';
import { Screen } from '@/components/Screen';
import { StatusChip } from '@/components/StatusChip';
import { usePermission } from '@/contexts/AuthContext';
import { useFeedback } from '@/contexts/FeedbackContext';
import { getErrorMessage } from '@/services/api/errors';
import { colors, radius, spacing, statusColors, type StatusTone } from '@/theme/tokens';
import type {
  Condition,
  DiagnosticDetail,
  DiagnosticFinding,
  DiagnosticPhoto,
  InspectionResultValue,
  Severity,
} from '@/types/api';
import { formatDate } from '@/utils/format';
import { pickImageFile } from '@/utils/pickImage';

import { useCreateOrder, useCreateQuote } from '@/features/serviceOrders/queries';

import {
  useConcludeDiagnostic,
  useDiagnostic,
  usePhotoUrl,
  useRemovePhoto,
  useReopenDiagnostic,
  useUpdateDiagnostic,
  useUploadPhoto,
} from './queries';

const CONDITIONS: { value: Condition; label: string; tone: StatusTone }[] = [
  { value: 'BOM', label: 'Bom', tone: 'success' },
  { value: 'ATENCAO', label: 'Atenção', tone: 'warning' },
  { value: 'URGENTE', label: 'Urgente', tone: 'danger' },
  { value: 'NA', label: 'N.A.', tone: 'info' },
];

const SEVERITIES: { value: Severity; label: string; tone: StatusTone }[] = [
  { value: 'BAIXA', label: 'Baixa', tone: 'info' },
  { value: 'MEDIA', label: 'Média', tone: 'warning' },
  { value: 'ALTA', label: 'Alta', tone: 'progress' },
  { value: 'CRITICA', label: 'Crítica', tone: 'danger' },
];

interface Draft {
  customer_complaint: string;
  technical_diagnosis: string;
  recommendations: string;
  symptoms: string;
  findings: DiagnosticFinding[];
  results: Record<string, InspectionResultValue>;
}

function toDraft(d: DiagnosticDetail): Draft {
  return {
    customer_complaint: d.customer_complaint,
    technical_diagnosis: d.technical_diagnosis,
    recommendations: d.recommendations,
    symptoms: d.symptoms.join('\n'),
    findings: d.findings.map((f) => ({ ...f })),
    results: Object.fromEntries(d.results.map((r) => [r.item, { ...r }])),
  };
}

function Section({ title, subtitle, children }: { title: string; subtitle?: string; children: React.ReactNode }) {
  return (
    <Card mode="outlined" style={styles.section}>
      <Card.Content style={styles.sectionContent}>
        <View>
          <Text variant="titleMedium" style={styles.sectionTitle}>
            {title}
          </Text>
          {subtitle ? <Text style={styles.muted}>{subtitle}</Text> : null}
        </View>
        {children}
      </Card.Content>
    </Card>
  );
}

function PhotoTile({ photo, onRemove }: { photo: DiagnosticPhoto; onRemove?: () => void }) {
  const url = usePhotoUrl(photo.id);
  return (
    <View style={styles.photo}>
      {url.data ? (
        <Image source={{ uri: url.data }} style={styles.photoImage} resizeMode="cover" accessibilityLabel={photo.caption || 'Fotografia'} />
      ) : (
        <View style={[styles.photoImage, styles.photoLoading]}>
          <ActivityIndicator />
        </View>
      )}
      <View style={styles.photoFooter}>
        <Text variant="bodySmall" numberOfLines={1} style={styles.photoCaption}>
          {photo.caption || 'Sem legenda'}
        </Text>
        {onRemove ? <IconButton icon="delete-outline" size={18} accessibilityLabel="Remover fotografia" onPress={onRemove} /> : null}
      </View>
    </View>
  );
}

/** Abre o selector de ficheiros do browser (Web). */
function DocumentsActions({ diagnostic }: { diagnostic: DiagnosticDetail }) {
  const router = useRouter();
  const canQuote = usePermission('quotes.manage');
  const canOrder = usePermission('service_orders.manage');
  const createQuote = useCreateQuote();
  const createOrder = useCreateOrder();
  const { notifyError } = useFeedback();
  if (!canQuote && !canOrder) return null;
  return (
    <View style={styles.headerActions}>
      {canQuote ? (
        <Button
          mode="outlined"
          icon="file-document-edit-outline"
          loading={createQuote.isPending}
          onPress={() =>
            createQuote
              .mutateAsync({ diagnostic: diagnostic.id, items: [] })
              .then((q) => router.push(`/quotes/${q.id}`))
              .catch(notifyError)
          }
        >
          Gerar orçamento
        </Button>
      ) : null}
      {canOrder ? (
        <Button
          mode="outlined"
          icon="clipboard-plus-outline"
          loading={createOrder.isPending}
          onPress={() =>
            createOrder
              .mutateAsync({ diagnostic: diagnostic.id })
              .then((o) => router.push(`/orders/${o.id}`))
              .catch(notifyError)
          }
        >
          Abrir OS
        </Button>
      ) : null}
    </View>
  );
}

function DiagnosticEditor({ diagnostic }: { diagnostic: DiagnosticDetail }) {
  const canManage = usePermission('diagnostics.manage');
  const canReopen = usePermission('diagnostics.reopen');
  const open = diagnostic.status === 'EM_CURSO';
  const editable = canManage && open;
  const update = useUpdateDiagnostic();
  const conclude = useConcludeDiagnostic();
  const reopen = useReopenDiagnostic();
  const upload = useUploadPhoto(diagnostic.id);
  const removePhoto = useRemovePhoto(diagnostic.id);
  const { notify, notifyError } = useFeedback();
  const [draft, setDraft] = useState<Draft>(() => toDraft(diagnostic));
  const [dirty, setDirty] = useState(false);
  const [newFinding, setNewFinding] = useState<DiagnosticFinding>({ description: '', severity: 'MEDIA', is_future_recommendation: false });
  const [caption, setCaption] = useState('');
  const [confirmConclude, setConfirmConclude] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setDraft(toDraft(diagnostic));
    setDirty(false);
  }, [diagnostic]);

  const change = (patch: Partial<Draft>) => {
    setDraft((d) => ({ ...d, ...patch }));
    setDirty(true);
  };

  const groups = useMemo(() => {
    const map = new Map<string, NonNullable<DiagnosticDetail['template']>['items']>();
    for (const item of diagnostic.template?.items ?? []) {
      map.set(item.group, [...(map.get(item.group) ?? []), item]);
    }
    return [...map.entries()];
  }, [diagnostic.template]);

  const counts = useMemo(() => {
    const values = Object.values(draft.results);
    return {
      done: values.length,
      total: diagnostic.template?.items.length ?? 0,
      urgent: values.filter((r) => r.condition === 'URGENTE').length,
      attention: values.filter((r) => r.condition === 'ATENCAO').length,
    };
  }, [draft.results, diagnostic.template]);

  const save = async () => {
    setError(null);
    try {
      await update.mutateAsync({
        id: diagnostic.id,
        input: {
          customer_complaint: draft.customer_complaint,
          technical_diagnosis: draft.technical_diagnosis,
          recommendations: draft.recommendations,
          symptoms: draft.symptoms.split('\n').map((s) => s.trim()).filter(Boolean),
          findings: draft.findings,
          results: Object.values(draft.results),
        },
      });
      notify('Diagnóstico guardado.');
      return true;
    } catch (err) {
      setError(getErrorMessage(err));
      return false;
    }
  };

  const doConclude = async () => {
    setConfirmConclude(false);
    if (dirty && !(await save())) return;
    try {
      await conclude.mutateAsync(diagnostic.id);
      notify('Diagnóstico concluído.');
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  const addPhoto = async () => {
    const file = await pickImageFile();
    if (!file) return;
    try {
      await upload.mutateAsync({ file, name: file.name, caption });
      setCaption('');
      notify('Fotografia adicionada.');
    } catch (err) {
      notifyError(err);
    }
  };

  return (
    <View style={styles.editor}>
      {/* Cabeçalho */}
      <Card mode="outlined" style={styles.section}>
        <Card.Content style={styles.header}>
          <View style={styles.headerTexts}>
            <Text variant="headlineSmall" style={styles.plate}>
              {diagnostic.vehicle.plate}
            </Text>
            <Text variant="titleMedium">
              {diagnostic.vehicle.make} {diagnostic.vehicle.model}
            </Text>
            <Text style={styles.muted}>
              {diagnostic.customer.name}
              {diagnostic.customer.phone ? ` · ${diagnostic.customer.phone}` : ''}
            </Text>
            <Text style={styles.muted}>
              Entrada: {diagnostic.mileage_in.toLocaleString('pt-PT')} km · {formatDate(diagnostic.created_at)} ·{' '}
              {diagnostic.performed_by?.full_name ?? 'técnico por atribuir'}
            </Text>
          </View>
          <View style={styles.headerActions}>
            <StatusChip label={diagnostic.status_label} tone={open ? 'warning' : 'success'} />
            {editable ? (
              <>
                <Button mode="outlined" icon="content-save-outline" disabled={!dirty || update.isPending} loading={update.isPending} onPress={() => void save()}>
                  Guardar
                </Button>
                <Button mode="contained" icon="check-circle-outline" loading={conclude.isPending} onPress={() => setConfirmConclude(true)}>
                  Concluir
                </Button>
              </>
            ) : null}
            {!open ? <DocumentsActions diagnostic={diagnostic} /> : null}
            {!open && canReopen ? (
              <Button
                mode="outlined"
                icon="lock-open-variant-outline"
                loading={reopen.isPending}
                onPress={() => reopen.mutateAsync(diagnostic.id).then(() => notify('Diagnóstico reaberto.')).catch(notifyError)}
              >
                Reabrir
              </Button>
            ) : null}
          </View>
        </Card.Content>
      </Card>
      {error ? (
        <View style={styles.errorBox}>
          <Text style={styles.errorText}>{error}</Text>
        </View>
      ) : null}
      {dirty ? <Text style={styles.dirty}>Alterações por guardar.</Text> : null}

      <View style={styles.columns}>
        <View style={styles.column}>
          <Section title="Reclamação e sintomas" subtitle="O que o cliente relata.">
            <TextInput mode="outlined" label="Reclamação do cliente" value={draft.customer_complaint} editable={editable} multiline onChangeText={(v) => change({ customer_complaint: v })} />
            <TextInput mode="outlined" label="Sintomas (um por linha)" value={draft.symptoms} editable={editable} multiline numberOfLines={3} onChangeText={(v) => change({ symptoms: v })} />
          </Section>

          <Section
            title="Problemas e recomendações"
            subtitle="Problemas identificados com gravidade; marque os que são para mais tarde."
          >
            {draft.findings.length === 0 ? <Text style={styles.muted}>Nenhum problema registado.</Text> : null}
            {draft.findings.map((f, index) => {
              const severity = SEVERITIES.find((s) => s.value === f.severity)!;
              return (
                <View key={index} style={styles.finding}>
                  <StatusChip label={severity.label} tone={severity.tone} />
                  <Text style={styles.findingText}>
                    {f.description}
                    {f.is_future_recommendation ? ' · recomendação futura' : ''}
                  </Text>
                  {editable ? (
                    <IconButton icon="close" size={18} accessibilityLabel="Remover problema" onPress={() => change({ findings: draft.findings.filter((_, i) => i !== index) })} />
                  ) : null}
                </View>
              );
            })}
            {editable ? (
              <View style={styles.newFinding}>
                <TextInput mode="outlined" dense label="Novo problema ou recomendação" value={newFinding.description} onChangeText={(v) => setNewFinding({ ...newFinding, description: v })} />
                <View style={styles.chips}>
                  {SEVERITIES.map((s) => (
                    <Chip key={s.value} compact selected={newFinding.severity === s.value} showSelectedOverlay onPress={() => setNewFinding({ ...newFinding, severity: s.value })}>
                      {s.label}
                    </Chip>
                  ))}
                </View>
                <View style={styles.switchRow}>
                  <Text>Recomendação futura (não urgente)</Text>
                  <Switch value={newFinding.is_future_recommendation} onValueChange={(v) => setNewFinding({ ...newFinding, is_future_recommendation: v })} />
                </View>
                <Button
                  mode="outlined"
                  icon="plus"
                  disabled={!newFinding.description.trim()}
                  onPress={() => {
                    change({ findings: [...draft.findings, { ...newFinding, description: newFinding.description.trim() }] });
                    setNewFinding({ description: '', severity: 'MEDIA', is_future_recommendation: false });
                  }}
                >
                  Adicionar
                </Button>
              </View>
            ) : null}
          </Section>

          <Section title="Diagnóstico técnico" subtitle="Obrigatório para concluir.">
            <TextInput mode="outlined" label="Diagnóstico técnico" value={draft.technical_diagnosis} editable={editable} multiline numberOfLines={4} onChangeText={(v) => change({ technical_diagnosis: v })} />
            <TextInput mode="outlined" label="Recomendações ao cliente" value={draft.recommendations} editable={editable} multiline numberOfLines={3} onChangeText={(v) => change({ recommendations: v })} />
          </Section>
        </View>

        <View style={styles.column}>
          <Section
            title={`Inspecção · ${diagnostic.template?.name ?? 'sem checklist'}`}
            subtitle={`${counts.done}/${counts.total} itens verificados · ${counts.urgent} urgente(s) · ${counts.attention} em atenção`}
          >
            {groups.map(([group, items]) => (
              <View key={group} style={styles.group}>
                <Text variant="labelLarge" style={styles.groupTitle}>
                  {group}
                </Text>
                {items.map((item) => {
                  const current = draft.results[item.id]?.condition;
                  return (
                    <View key={item.id} style={styles.checkRow}>
                      <Text style={styles.checkLabel}>{item.label}</Text>
                      <View style={styles.chips}>
                        {CONDITIONS.map((c) => {
                          const selected = current === c.value;
                          return (
                            <Chip
                              key={c.value}
                              compact
                              disabled={!editable}
                              selected={selected}
                              style={selected && { backgroundColor: statusColors[c.tone].background }}
                              textStyle={selected ? { color: statusColors[c.tone].text, fontWeight: '600' } : undefined}
                              onPress={() => {
                                const results = { ...draft.results };
                                if (selected) delete results[item.id];
                                else results[item.id] = { item: item.id, condition: c.value, note: results[item.id]?.note ?? '' };
                                change({ results });
                              }}
                            >
                              {c.label}
                            </Chip>
                          );
                        })}
                      </View>
                    </View>
                  );
                })}
              </View>
            ))}
          </Section>

          <Section title="Fotografias" subtitle="JPEG, PNG ou WEBP até 10 MB.">
            <View style={styles.photos}>
              {diagnostic.photos.map((p) => (
                <PhotoTile
                  key={p.id}
                  photo={p}
                  onRemove={editable ? () => removePhoto.mutateAsync(p.id).catch(notifyError) : undefined}
                />
              ))}
              {diagnostic.photos.length === 0 ? <Text style={styles.muted}>Sem fotografias.</Text> : null}
            </View>
            {editable ? (
              Platform.OS === 'web' ? (
                <View style={styles.uploadRow}>
                  <TextInput mode="outlined" dense label="Legenda (opcional)" value={caption} onChangeText={setCaption} style={styles.grow} />
                  <Button mode="outlined" icon="camera-plus-outline" loading={upload.isPending} disabled={upload.isPending} onPress={() => void addPhoto()}>
                    Adicionar fotografia
                  </Button>
                </View>
              ) : (
                <Text style={styles.muted}>A câmara no telemóvel chega com a app móvel.</Text>
              )
            ) : null}
          </Section>
        </View>
      </View>

      <ConfirmDialog
        visible={confirmConclude}
        title="Concluir diagnóstico"
        message="Depois de concluído, o diagnóstico fica bloqueado (a gestão pode reabri-lo). As alterações por guardar são gravadas primeiro."
        confirmLabel="Concluir"
        onConfirm={() => void doConclude()}
        onDismiss={() => setConfirmConclude(false)}
      />
    </View>
  );
}

export function DiagnosticDetailScreen() {
  // A Recepção consulta o diagnóstico, mas não tem a lista.
  const canSeeList = usePermission('diagnostics.manage');
  const { id } = useLocalSearchParams<{ id: string }>();
  const router = useRouter();
  const diagnostic = useDiagnostic(String(id));
  return (
    <Screen>
      <PageHeader
        title="Diagnóstico"
        subtitle="Inspecção, problemas encontrados e recomendações."
        actions={
          canSeeList ? (
            <Button icon="arrow-left" onPress={() => router.push('/diagnostics')}>
              Diagnósticos
            </Button>
          ) : (
            <Button icon="arrow-left" onPress={() => (router.canGoBack() ? router.back() : router.replace('/home'))}>
              Voltar
            </Button>
          )
        }
      />
      <QueryState query={diagnostic} loadingMessage="A carregar diagnóstico…">
        {(detail) => <DiagnosticEditor diagnostic={detail} />}
      </QueryState>
    </Screen>
  );
}

const styles = StyleSheet.create({
  editor: { gap: spacing.md },
  section: { backgroundColor: colors.white },
  sectionContent: { gap: spacing.md },
  sectionTitle: { color: colors.navy900, fontWeight: '600' },
  header: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.lg, alignItems: 'center' },
  headerTexts: { flex: 1, minWidth: 260, gap: 2 },
  plate: { color: colors.navy900, fontWeight: '700', letterSpacing: 1 },
  headerActions: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm, alignItems: 'center' },
  columns: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.md, alignItems: 'flex-start' },
  column: { flexGrow: 1, flexBasis: 420, gap: spacing.md },
  muted: { color: colors.textMuted },
  dirty: { color: statusColors.warning.text },
  errorBox: { backgroundColor: statusColors.danger.background, padding: spacing.md, borderRadius: radius.sm },
  errorText: { color: statusColors.danger.text },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.xs },
  finding: { flexDirection: 'row', alignItems: 'center', gap: spacing.sm },
  findingText: { flex: 1 },
  newFinding: { gap: spacing.sm, borderTopWidth: 1, borderTopColor: colors.border, paddingTop: spacing.md },
  switchRow: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' },
  group: { gap: spacing.xs },
  groupTitle: { color: colors.navy700, marginTop: spacing.xs },
  checkRow: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', justifyContent: 'space-between', gap: spacing.sm, paddingVertical: 2 },
  checkLabel: { flexGrow: 1, flexBasis: 160 },
  photos: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm },
  photo: { width: 150, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.border, overflow: 'hidden' },
  photoImage: { width: 150, height: 110, backgroundColor: colors.background },
  photoLoading: { alignItems: 'center', justifyContent: 'center' },
  photoFooter: { flexDirection: 'row', alignItems: 'center', paddingLeft: spacing.sm },
  photoCaption: { flex: 1 },
  uploadRow: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm, alignItems: 'center' },
  grow: { flexGrow: 1, flexBasis: 200 },
});
