import { useEffect, useState } from 'react';
import { ScrollView, StyleSheet, View } from 'react-native';
import { Portal, Switch, Text } from 'react-native-paper';

import { SegmentedButtons } from '@/components/SegmentedButtons';
import { Chip, Dialog, TextInput } from '@/components/paper';
import { Button } from '@/components/Button';
import { useFeedback } from '@/contexts/FeedbackContext';
import { getErrorMessage } from '@/services/api/errors';
import type { StockAction } from '@/services/api/inventory';
import { colors, spacing } from '@/theme/tokens';
import type { Part, PartDetail, Tool, ToolCondition, Unit } from '@/types/api';
import { formatQty } from '@/utils/format';

import {
  useCreatePartCategory,
  usePartCategories,
  useSavePart,
  useSaveTool,
  useStockAction,
} from './queries';
import { TOOL_CONDITIONS, toDecimal } from './shared';

const UNITS: { value: Unit; label: string }[] = [
  { value: 'UN', label: 'Unidade' },
  { value: 'L', label: 'Litro' },
  { value: 'M', label: 'Metro' },
  { value: 'KG', label: 'Kg' },
  { value: 'JOGO', label: 'Jogo' },
];

// --- Peça ------------------------------------------------------------------------------

export function PartFormDialog({
  visible,
  part,
  onDismiss,
  onSaved,
}: {
  visible: boolean;
  part: Part | null;
  onDismiss: () => void;
  onSaved?: (part: PartDetail) => void;
}) {
  const save = useSavePart();
  const categories = usePartCategories();
  const createCategory = useCreatePartCategory();
  const [sku, setSku] = useState('');
  const [name, setName] = useState('');
  const [brand, setBrand] = useState('');
  const [ref, setRef] = useState('');
  const [unit, setUnit] = useState<Unit>('UN');
  const [category, setCategory] = useState<string | null>(null);
  const [newCategory, setNewCategory] = useState('');
  const [salePrice, setSalePrice] = useState('');
  const [minStock, setMinStock] = useState('');
  const [location, setLocation] = useState('');
  const [active, setActive] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!visible) return;
    setSku(part?.sku ?? '');
    setName(part?.name ?? '');
    setBrand(part?.brand ?? '');
    setRef(part?.manufacturer_ref ?? '');
    setUnit(part?.unit ?? 'UN');
    setCategory(part?.category?.id ?? null);
    setNewCategory('');
    setSalePrice(part ? String(Number(part.sale_price)) : '');
    setMinStock(part ? String(Number(part.min_stock)) : '');
    setLocation(part?.location ?? '');
    setActive(part?.is_active ?? true);
    setError(null);
  }, [visible, part]);

  const price = salePrice.trim() ? toDecimal(salePrice) : '0';
  const minimum = minStock.trim() ? toDecimal(minStock) : '0';
  const ready = sku.trim() && name.trim() && price !== null && minimum !== null;

  const addCategory = async () => {
    if (!newCategory.trim()) return;
    try {
      const created = await createCategory.mutateAsync(newCategory.trim());
      setCategory(created.id);
      setNewCategory('');
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  const submit = async () => {
    if (!ready) return;
    setError(null);
    try {
      const saved = await save.mutateAsync({
        id: part?.id,
        input: {
          sku: sku.trim(),
          name: name.trim(),
          brand: brand.trim(),
          manufacturer_ref: ref.trim(),
          unit,
          category,
          sale_price: price!,
          min_stock: minimum!,
          location: location.trim(),
          ...(part ? { is_active: active } : {}),
        },
      });
      onDismiss();
      onSaved?.(saved);
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  return (
    <Portal>
      <Dialog visible={visible} onDismiss={onDismiss} style={styles.dialog}>
        <Dialog.Title>{part ? 'Editar peça' : 'Nova peça'}</Dialog.Title>
        <Dialog.ScrollArea style={styles.scrollArea}>
          <ScrollView contentContainerStyle={styles.content} keyboardShouldPersistTaps="handled">
            <View style={styles.row}>
              <TextInput mode="outlined" dense label="Código (SKU)" value={sku} onChangeText={setSku} style={styles.small} autoCapitalize="characters" />
              <TextInput mode="outlined" dense label="Nome" value={name} onChangeText={setName} style={styles.grow} />
            </View>
            <View style={styles.row}>
              <TextInput mode="outlined" dense label="Marca" value={brand} onChangeText={setBrand} style={styles.grow} />
              <TextInput mode="outlined" dense label="Referência do fabricante" value={ref} onChangeText={setRef} style={styles.grow} />
            </View>
            <Text variant="labelLarge">Unidade</Text>
            <SegmentedButtons value={unit} onValueChange={(v) => setUnit(v as Unit)} buttons={UNITS} />
            <Text variant="labelLarge">Categoria</Text>
            <View style={styles.chips}>
              <Chip selected={category === null} showSelectedOverlay onPress={() => setCategory(null)}>
                Sem categoria
              </Chip>
              {(categories.data?.results ?? []).map((c) => (
                <Chip key={c.id} selected={category === c.id} showSelectedOverlay onPress={() => setCategory(c.id)}>
                  {c.name}
                </Chip>
              ))}
            </View>
            <View style={styles.row}>
              <TextInput mode="outlined" dense label="Nova categoria" value={newCategory} onChangeText={setNewCategory} style={styles.grow} />
              <Button onPress={() => void addCategory()} disabled={!newCategory.trim()} loading={createCategory.isPending}>
                Adicionar
              </Button>
            </View>
            <View style={styles.row}>
              <TextInput mode="outlined" dense label="Preço de venda (Kz)" keyboardType="decimal-pad" value={salePrice} onChangeText={setSalePrice} style={styles.grow} error={price === null} />
              <TextInput mode="outlined" dense label="Estoque mínimo" keyboardType="decimal-pad" value={minStock} onChangeText={setMinStock} style={styles.grow} error={minimum === null} />
            </View>
            <TextInput mode="outlined" dense label="Localização (prateleira, armário…)" value={location} onChangeText={setLocation} />
            {part ? (
              <View style={styles.switchRow}>
                <Switch value={active} onValueChange={setActive} />
                <Text>{active ? 'Activa (aparece em orçamentos e OS)' : 'Inactiva'}</Text>
              </View>
            ) : (
              <Text style={styles.muted}>O estoque e o custo médio resultam das entradas de estoque.</Text>
            )}
            {error ? <Text style={styles.error}>{error}</Text> : null}
          </ScrollView>
        </Dialog.ScrollArea>
        <Dialog.Actions>
          <Button onPress={onDismiss}>Cancelar</Button>
          <Button mode="contained" disabled={!ready || save.isPending} loading={save.isPending} onPress={() => void submit()}>
            Guardar
          </Button>
        </Dialog.Actions>
      </Dialog>
    </Portal>
  );
}

// --- Movimentos de stock ------------------------------------------------------------------

export type StockMode = 'receive' | 'adjust' | 'level';

const TITLES: Record<StockMode, string> = {
  receive: 'Entrada de estoque',
  adjust: 'Ajuste de estoque',
  level: 'Mínimo e localização',
};

export function StockActionDialog({
  part,
  mode,
  onDismiss,
}: {
  part: PartDetail;
  mode: StockMode | null;
  onDismiss: () => void;
}) {
  const { notify } = useFeedback();
  const run = useStockAction(part.id);
  // Mínimo e localização são campos da peça: guardam-se com PATCH parts/{id}/.
  const savePart = useSavePart();
  const [quantity, setQuantity] = useState('');
  const [direction, setDirection] = useState<'+' | '-'>('+');
  const [cost, setCost] = useState('');
  const [reason, setReason] = useState('');
  const [location, setLocation] = useState('');
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!mode) return;
    setQuantity(mode === 'level' ? String(Number(part.min_stock)) : '');
    setDirection('+');
    setCost(mode === 'receive' && Number(part.average_cost) ? String(Number(part.average_cost)) : '');
    setReason('');
    setLocation(part.location ?? '');
    setError(null);
  }, [mode, part.average_cost, part.min_stock, part.location]);

  if (!mode) return null;

  const qty = toDecimal(quantity);
  const unitCost = toDecimal(cost);

  let action: StockAction | null = null;
  if (mode === 'receive' && qty && Number(qty) > 0 && unitCost !== null) {
    action = { action: 'receive', input: { quantity: qty, unit_cost: unitCost, reason: reason.trim() } };
  } else if (mode === 'adjust' && qty && Number(qty) > 0 && reason.trim()) {
    action = { action: 'adjust', input: { delta: direction === '-' ? `-${qty}` : qty, reason: reason.trim() } };
  }
  const minimum = quantity.trim() ? qty : '0';
  const ready = mode === 'level' ? minimum !== null : action !== null;
  const pending = run.isPending || savePart.isPending;

  const submit = async () => {
    if (!ready) return;
    setError(null);
    try {
      if (mode === 'level') {
        await savePart.mutateAsync({ id: part.id, input: { min_stock: minimum!, location: location.trim() } });
        notify('Mínimo e localização guardados.');
      } else {
        await run.mutateAsync(action!);
        notify('Movimento registado.');
      }
      onDismiss();
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  return (
    <Portal>
      <Dialog visible onDismiss={onDismiss} style={styles.dialog}>
        <Dialog.Title>{TITLES[mode]}</Dialog.Title>
        <Dialog.ScrollArea style={styles.scrollArea}>
          <ScrollView contentContainerStyle={styles.content} keyboardShouldPersistTaps="handled">
            <Text style={styles.muted}>
              {part.sku} · {part.name}
            </Text>
            {mode !== 'level' ? (
              <Text style={styles.muted}>Estoque actual: {formatQty(part.quantity, part.unit)}</Text>
            ) : null}
            {mode === 'adjust' ? (
              <SegmentedButtons
                value={direction}
                onValueChange={(v) => setDirection(v as '+' | '-')}
                buttons={[
                  { value: '+', label: 'Aumentar' },
                  { value: '-', label: 'Diminuir' },
                ]}
              />
            ) : null}
            {mode === 'level' ? (
              <>
                <TextInput mode="outlined" dense label={`Estoque mínimo (${part.unit_label.toLowerCase()})`} keyboardType="decimal-pad" value={quantity} onChangeText={setQuantity} error={quantity.trim() !== '' && qty === null} />
                <TextInput mode="outlined" dense label="Localização (prateleira, armário…)" value={location} onChangeText={setLocation} />
              </>
            ) : (
              <TextInput mode="outlined" dense label={`Quantidade (${part.unit_label.toLowerCase()})`} keyboardType="decimal-pad" value={quantity} onChangeText={setQuantity} error={quantity.trim() !== '' && qty === null} />
            )}
            {mode === 'receive' ? (
              <TextInput mode="outlined" dense label="Custo unitário (Kz)" keyboardType="decimal-pad" value={cost} onChangeText={setCost} error={cost.trim() !== '' && unitCost === null} />
            ) : null}
            {mode !== 'level' ? (
              <TextInput
                mode="outlined"
                dense
                label={mode === 'adjust' ? 'Motivo (obrigatório)' : 'Observação'}
                value={reason}
                onChangeText={setReason}
              />
            ) : null}
            {mode === 'adjust' ? (
              <Text style={styles.muted}>Os movimentos nunca se apagam: um ajuste errado corrige-se com o movimento inverso.</Text>
            ) : null}
            {error ? <Text style={styles.error}>{error}</Text> : null}
          </ScrollView>
        </Dialog.ScrollArea>
        <Dialog.Actions>
          <Button onPress={onDismiss}>Cancelar</Button>
          <Button mode="contained" disabled={!ready || pending} loading={pending} onPress={() => void submit()}>
            Confirmar
          </Button>
        </Dialog.Actions>
      </Dialog>
    </Portal>
  );
}

// --- Ferramenta ---------------------------------------------------------------------------

export function ToolDialog({ visible, tool, onDismiss }: { visible: boolean; tool: Tool | null; onDismiss: () => void }) {
  const save = useSaveTool();
  const [code, setCode] = useState('');
  const [name, setName] = useState('');
  const [condition, setCondition] = useState<ToolCondition>('OPERACIONAL');
  const [location, setLocation] = useState('');
  const [notes, setNotes] = useState('');
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!visible) return;
    setCode(tool?.code ?? '');
    setName(tool?.name ?? '');
    setCondition(tool?.condition ?? 'OPERACIONAL');
    setLocation(tool?.location ?? '');
    setNotes(tool?.notes ?? '');
    setError(null);
  }, [visible, tool]);

  const ready = code.trim() && name.trim();

  const submit = async () => {
    if (!ready) return;
    setError(null);
    try {
      await save.mutateAsync({
        id: tool?.id,
        input: { code: code.trim(), name: name.trim(), condition, location: location.trim(), notes: notes.trim() },
      });
      onDismiss();
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  return (
    <Portal>
      <Dialog visible={visible} onDismiss={onDismiss} style={styles.dialog}>
        <Dialog.Title>{tool ? 'Editar ferramenta' : 'Nova ferramenta'}</Dialog.Title>
        <Dialog.ScrollArea style={styles.scrollArea}>
          <ScrollView contentContainerStyle={styles.content} keyboardShouldPersistTaps="handled">
            <View style={styles.row}>
              <TextInput mode="outlined" dense label="Código" value={code} onChangeText={setCode} style={styles.small} autoCapitalize="characters" />
              <TextInput mode="outlined" dense label="Nome" value={name} onChangeText={setName} style={styles.grow} />
            </View>
            <Text variant="labelLarge">Estado</Text>
            <SegmentedButtons value={condition} onValueChange={(v) => setCondition(v as ToolCondition)} buttons={TOOL_CONDITIONS} />
            <TextInput mode="outlined" dense label="Localização" value={location} onChangeText={setLocation} />
            <TextInput mode="outlined" dense label="Notas" value={notes} onChangeText={setNotes} multiline />
            {error ? <Text style={styles.error}>{error}</Text> : null}
          </ScrollView>
        </Dialog.ScrollArea>
        <Dialog.Actions>
          <Button onPress={onDismiss}>Cancelar</Button>
          <Button mode="contained" disabled={!ready || save.isPending} loading={save.isPending} onPress={() => void submit()}>
            Guardar
          </Button>
        </Dialog.Actions>
      </Dialog>
    </Portal>
  );
}

const styles = StyleSheet.create({
  dialog: { maxWidth: 620, width: '94%', alignSelf: 'center', maxHeight: '94%' },
  scrollArea: { paddingHorizontal: 0 },
  content: { gap: spacing.md, padding: spacing.lg },
  row: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm, alignItems: 'center' },
  grow: { flexGrow: 1, flexBasis: 200 },
  small: { width: 150 },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm },
  switchRow: { flexDirection: 'row', alignItems: 'center', gap: spacing.sm },
  muted: { color: colors.textMuted },
  error: { color: colors.error },
});
