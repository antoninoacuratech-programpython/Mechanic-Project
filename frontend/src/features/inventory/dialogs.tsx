import { useEffect, useState } from 'react';
import { ScrollView, StyleSheet, View } from 'react-native';
import { Chip, Dialog, Portal, SegmentedButtons, Switch, Text, TextInput } from 'react-native-paper';

import { Button } from '@/components/Button';
import { useFeedback } from '@/contexts/FeedbackContext';
import { getErrorMessage } from '@/services/api/errors';
import type { StockAction } from '@/services/api/inventory';
import { colors, spacing } from '@/theme/tokens';
import type { Part, PartDetail, StockLevel, Tool, ToolCondition, Unit } from '@/types/api';
import { formatQty } from '@/utils/format';

import {
  useCreatePartCategory,
  usePartCategories,
  useSavePart,
  useSaveTool,
  useStockAction,
} from './queries';
import { TOOL_CONDITIONS, toDecimal, useSingleWorkshop, WorkshopChips } from './shared';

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
              <TextInput mode="outlined" dense label="Stock mínimo" keyboardType="decimal-pad" value={minStock} onChangeText={setMinStock} style={styles.grow} error={minimum === null} />
            </View>
            {part ? (
              <View style={styles.switchRow}>
                <Switch value={active} onValueChange={setActive} />
                <Text>{active ? 'Activa (aparece em orçamentos e OS)' : 'Inactiva'}</Text>
              </View>
            ) : (
              <Text style={styles.muted}>O custo médio é calculado a partir das entradas de stock.</Text>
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

export type StockMode = 'receive' | 'adjust' | 'transfer' | 'level';

const TITLES: Record<StockMode, string> = {
  receive: 'Entrada de stock',
  adjust: 'Ajuste de stock',
  transfer: 'Transferência entre oficinas',
  level: 'Mínimo e localização',
};

export function StockActionDialog({
  part,
  mode,
  level,
  onDismiss,
}: {
  part: PartDetail;
  mode: StockMode | null;
  /** Nível a editar (modo `level`). */
  level?: StockLevel | null;
  onDismiss: () => void;
}) {
  const { notify } = useFeedback();
  const run = useStockAction(part.id);
  const single = useSingleWorkshop();
  const [workshop, setWorkshop] = useState<string | null>(null);
  const [target, setTarget] = useState<string | null>(null);
  const [quantity, setQuantity] = useState('');
  const [direction, setDirection] = useState<'+' | '-'>('+');
  const [cost, setCost] = useState('');
  const [reason, setReason] = useState('');
  const [location, setLocation] = useState('');
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!mode) return;
    setWorkshop(level?.workshop.id ?? single);
    setTarget(null);
    setQuantity(mode === 'level' && level?.min_stock ? String(Number(level.min_stock)) : '');
    setDirection('+');
    setCost(mode === 'receive' && Number(part.average_cost) ? String(Number(part.average_cost)) : '');
    setReason('');
    setLocation(level?.location ?? '');
    setError(null);
  }, [mode, level, single, part.average_cost]);

  if (!mode) return null;

  const qty = toDecimal(quantity);
  const unitCost = toDecimal(cost);
  const available = part.levels.find((l) => l.workshop.id === workshop)?.quantity;

  let action: StockAction | null = null;
  if (workshop) {
    if (mode === 'receive' && qty && Number(qty) > 0 && unitCost !== null) {
      action = { action: 'receive', input: { workshop, quantity: qty, unit_cost: unitCost, reason: reason.trim() } };
    } else if (mode === 'adjust' && qty && Number(qty) > 0 && reason.trim()) {
      action = { action: 'adjust', input: { workshop, delta: direction === '-' ? `-${qty}` : qty, reason: reason.trim() } };
    } else if (mode === 'transfer' && target && qty && Number(qty) > 0) {
      action = { action: 'transfer', input: { source: workshop, target, quantity: qty, reason: reason.trim() } };
    } else if (mode === 'level' && (quantity.trim() === '' || qty !== null)) {
      action = { action: 'level', input: { workshop, min_stock: quantity.trim() ? qty : null, location: location.trim() } };
    }
  }

  const submit = async () => {
    if (!action) return;
    setError(null);
    try {
      await run.mutateAsync(action);
      notify(mode === 'level' ? 'Definições do stock guardadas.' : 'Movimento registado.');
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
            {mode === 'level' && level ? (
              <Text variant="labelLarge">{level.workshop.name}</Text>
            ) : (
              <WorkshopChips value={workshop} onChange={setWorkshop} label={mode === 'transfer' ? 'Oficina de origem' : 'Oficina'} />
            )}
            {workshop && mode !== 'level' ? (
              <Text style={styles.muted}>Stock actual nesta oficina: {formatQty(available ?? '0', part.unit)}</Text>
            ) : null}
            {mode === 'transfer' ? <WorkshopChips value={target} onChange={setTarget} label="Oficina de destino" exclude={workshop} /> : null}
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
                <TextInput mode="outlined" dense label="Stock mínimo nesta oficina (vazio = o da peça)" keyboardType="decimal-pad" value={quantity} onChangeText={setQuantity} error={quantity.trim() !== '' && qty === null} />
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
          <Button mode="contained" disabled={!action || run.isPending} loading={run.isPending} onPress={() => void submit()}>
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
  const single = useSingleWorkshop();
  const [workshop, setWorkshop] = useState<string | null>(null);
  const [code, setCode] = useState('');
  const [name, setName] = useState('');
  const [condition, setCondition] = useState<ToolCondition>('OPERACIONAL');
  const [location, setLocation] = useState('');
  const [notes, setNotes] = useState('');
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!visible) return;
    setWorkshop(tool?.workshop.id ?? single);
    setCode(tool?.code ?? '');
    setName(tool?.name ?? '');
    setCondition(tool?.condition ?? 'OPERACIONAL');
    setLocation(tool?.location ?? '');
    setNotes(tool?.notes ?? '');
    setError(null);
  }, [visible, tool, single]);

  const ready = workshop && code.trim() && name.trim();

  const submit = async () => {
    if (!ready) return;
    setError(null);
    try {
      await save.mutateAsync({
        id: tool?.id,
        input: { workshop: workshop!, code: code.trim(), name: name.trim(), condition, location: location.trim(), notes: notes.trim() },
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
            <WorkshopChips value={workshop} onChange={setWorkshop} />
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
