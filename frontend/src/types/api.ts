/**
 * Tipos das respostas da API (espelham os serializers do backend).
 *
 * Escritos manualmente; a geração automática a partir do OpenAPI
 * (`openapi-typescript`) será proposta quando os recursos estabilizarem.
 */

// --- Saúde ------------------------------------------------------------------

/** 'not_configured': dependência opcional ausente (Redis em desenvolvimento local). */
export type ComponentStatus = 'ok' | 'unavailable' | 'not_configured';

export interface Readiness {
  status: 'ok' | 'unavailable';
  components: {
    database: ComponentStatus;
    redis: ComponentStatus;
  };
}

// --- Comuns -----------------------------------------------------------------

export interface Paginated<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

/** Perfis da oficina. */
export type Role = 'ADMIN' | 'MANAGER' | 'RECEPTIONIST' | 'WORKSHOP_CHIEF' | 'MECHANIC' | 'WAREHOUSE' | 'CASHIER';

// --- Sessão -----------------------------------------------------------------

export interface UserSummary {
  id: string;
  email: string;
  first_name: string;
  last_name: string;
  full_name: string;
}

export interface Session {
  user: UserSummary;
  role: Role;
  role_label: string;
  permissions: string[];
}

export interface TokenResponse {
  access: string;
  access_expires_at: string;
  /** Apenas no mobile; na Web o refresh vai num cookie HttpOnly. */
  refresh?: string;
  session: Session;
}

// --- Equipa -----------------------------------------------------------------

export interface TeamMember {
  id: string;
  email: string;
  first_name: string;
  last_name: string;
  full_name: string;
  phone: string;
  role: Role;
  role_label: string;
  /** Desconto máximo (%) sem aprovação do gerente. */
  discount_limit: string;
  is_active: boolean;
  last_login: string | null;
  created_at: string;
}

export interface TeamMemberCreateInput {
  email: string;
  password: string;
  role: Role;
  first_name: string;
  last_name?: string;
  phone?: string;
  discount_limit?: string;
}

export interface TeamMemberUpdateInput {
  role?: Role;
  discount_limit?: string;
  first_name?: string;
  last_name?: string;
  phone?: string;
  /** Opcional: nova palavra-passe (termina as sessões do utilizador). */
  password?: string;
}

// --- Oficina ----------------------------------------------------------------

export interface Oficina {
  name: string;
  legal_name: string;
  nif: string;
  email: string;
  phone: string;
  address: string;
  city: string;
  province: string;
  currency: string;
  timezone: string;
  default_vat_rate: string | null;
  allow_negative_stock: boolean;
  quote_validity_days: number;
  updated_at: string;
}

export type OficinaInput = Partial<Omit<Oficina, 'currency' | 'updated_at'>>;

// --- Painéis ----------------------------------------------------------------

export type PanelKind = 'admin' | 'reception' | 'mechanic';
export type StatTone = 'success' | 'danger' | 'info' | 'warning' | 'neutral';

export interface PanelStat {
  key: string;
  label: string;
  value: number;
  kind: 'count' | 'money';
  tone: StatTone;
  hint?: string;
}

export interface PanelChart {
  key: string;
  title: string;
  type: 'columns' | 'bars';
  kind: 'count' | 'money';
  series: { key: string; label: string }[];
  /** `values` traz um valor por série, pela mesma ordem. */
  points: { key: string; label: string; values: number[] }[];
}

export interface Panel {
  panel: PanelKind;
  title: string;
  stats: PanelStat[];
  charts: PanelChart[];
}


// --- Clientes ------------------------------------------------------

export type CustomerType = 'INDIVIDUAL' | 'COMPANY';

export interface Customer {
  id: string;
  customer_type: CustomerType;
  customer_type_label: string;
  name: string;
  nif: string;
  id_document_number: string;
  phone: string;
  email: string;
  address: string;
  notes: string;
  marketing_consent: boolean;
  is_active: boolean;
  vehicle_count: number;
  created_at: string;
  updated_at: string;
}

export interface CustomerContact {
  id: string;
  customer: string;
  name: string;
  role: string;
  phone: string;
  email: string;
  created_at: string;
}

export interface CustomerDetail extends Customer {
  contacts: CustomerContact[];
}

export type CustomerInput = Partial<
  Pick<
    Customer,
    | 'customer_type'
    | 'name'
    | 'nif'
    | 'id_document_number'
    | 'phone'
    | 'email'
    | 'address'
    | 'notes'
    | 'marketing_consent'
  >
> & { confirm_duplicate?: boolean };

// --- Veículos ------------------------------------------------------

export type FuelType = 'GASOLINA' | 'GASOLEO' | 'HIBRIDO' | 'ELECTRICO' | 'GPL' | 'OUTRO';

export interface CustomerRef {
  id: string;
  name: string;
  phone: string;
}

export interface Vehicle {
  id: string;
  customer: CustomerRef;
  plate: string;
  make: string;
  model: string;
  year: number | null;
  color: string;
  vin: string;
  fuel_type: FuelType | '';
  fuel_type_label: string;
  current_mileage: number;
  notes: string;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface VehicleOwnership {
  id: string;
  customer: CustomerRef;
  start_date: string;
  end_date: string | null;
}

export interface VehicleDetail extends Vehicle {
  ownerships: VehicleOwnership[];
}

export interface MileageReading {
  id: string;
  value: number;
  source: string;
  source_label: string;
  override_reason: string;
  recorded_by: string | null;
  created_at: string;
}

export interface VehicleInput {
  customer?: string;
  plate?: string;
  make?: string;
  model?: string;
  year?: number | null;
  color?: string;
  vin?: string;
  fuel_type?: FuelType | '';
  current_mileage?: number;
  notes?: string;
}

// --- Mecânicos -----------------------------------------------------

export interface Specialty {
  id: string;
  name: string;
  is_active: boolean;
}

export type SkillLevel = 'JUNIOR' | 'PLENO' | 'SENIOR';

export interface MechanicSkill {
  specialty: Specialty;
  level: SkillLevel;
  level_label: string;
}

export interface Mechanic {
  id: string;
  user: { id: string; full_name: string; email: string } | null;
  full_name: string;
  phone: string;
  employee_code: string;
  /** Só presente com a permissão mechanics.cost. */
  hourly_cost?: string | null;
  notes: string;
  skills: MechanicSkill[];
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface MechanicInput {
  user?: string | null;
  full_name?: string;
  phone?: string;
  employee_code?: string;
  hourly_cost?: string | null;
  notes?: string;
  specialties?: { specialty: string; level: SkillLevel }[];
}

export interface MechanicCandidate {
  user_id: string;
  full_name: string;
  email: string;
  role: string;
  role_label: string;
}

export interface ScheduleSlot {
  weekday: number;
  weekday_label?: string;
  start_time: string;
  end_time: string;
}

export interface Absence {
  id: string;
  mechanic: string;
  start_at: string;
  end_at: string;
  reason: string;
  created_at: string;
}

// --- Agendamentos ----------------------------------------------------

export type AppointmentStatus =
  | 'AGENDADO'
  | 'CONFIRMADO'
  | 'EM_ATENDIMENTO'
  | 'CONCLUIDO'
  | 'CANCELADO'
  | 'NAO_COMPARECEU';

export interface Appointment {
  id: string;
  customer: { id: string; name: string; phone: string };
  vehicle: { id: string; plate: string; make: string; model: string };
  service: string;
  assigned_mechanic: { id: string; full_name: string } | null;
  start_at: string;
  end_at: string;
  status: AppointmentStatus;
  status_label: string;
  allowed_transitions: AppointmentStatus[];
  diagnostic_id: string | null;
  notes: string;
  cancel_reason: string;
  created_at: string;
  updated_at: string;
}

export interface AppointmentInput {
  customer?: string;
  vehicle?: string;
  service?: string;
  assigned_mechanic?: string | null;
  start_at?: string;
  end_at?: string;
  notes?: string;
  confirm_conflicts?: boolean;
}

export interface AppointmentConflict {
  type: 'OVERLAP' | 'ABSENCE' | 'OUTSIDE_SCHEDULE';
  appointment_id?: string;
  vehicle?: string;
  start_at?: string;
  end_at?: string;
}

// --- Diagnósticos ----------------------------------------------------

export type DiagnosticStatus = 'EM_CURSO' | 'CONCLUIDO';
export type Condition = 'BOM' | 'ATENCAO' | 'URGENTE' | 'NA';
export type Severity = 'BAIXA' | 'MEDIA' | 'ALTA' | 'CRITICA';

export interface InspectionItem {
  id: string;
  group: string;
  label: string;
  position: number;
}

export interface InspectionTemplate {
  id: string;
  name: string;
  is_active: boolean;
  items: InspectionItem[];
}

export interface Diagnostic {
  id: string;
  customer: { id: string; name: string; phone: string };
  vehicle: { id: string; plate: string; make: string; model: string };
  appointment: string | null;
  performed_by: { id: string; full_name: string } | null;
  mileage_in: number;
  customer_complaint: string;
  status: DiagnosticStatus;
  status_label: string;
  completed_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface DiagnosticFinding {
  description: string;
  severity: Severity;
  severity_label?: string;
  is_future_recommendation: boolean;
}

export interface InspectionResultValue {
  item: string;
  condition: Condition;
  note: string;
}

export interface DiagnosticPhoto {
  id: string;
  diagnostic: string;
  caption: string;
  content_type: string;
  size: number;
  created_at: string;
}

export interface DiagnosticDetail extends Diagnostic {
  technical_diagnosis: string;
  recommendations: string;
  template: InspectionTemplate | null;
  symptoms: string[];
  findings: DiagnosticFinding[];
  results: InspectionResultValue[];
  photos: DiagnosticPhoto[];
}

export interface DiagnosticCreateInput {
  appointment?: string | null;
  customer?: string;
  vehicle?: string;
  performed_by?: string | null;
  mileage_in: number;
  mileage_override_reason?: string;
  customer_complaint: string;
  symptoms?: string[];
}

export interface DiagnosticUpdateInput {
  customer_complaint?: string;
  technical_diagnosis?: string;
  recommendations?: string;
  performed_by?: string | null;
  symptoms?: string[];
  findings?: DiagnosticFinding[];
  results?: InspectionResultValue[];
}

// --- Orçamentos e OS -------------------------------------------------

export type ItemType = 'LABOUR' | 'PART' | 'OTHER';
export type QuoteStatus = 'RASCUNHO' | 'ENVIADO' | 'APROVADO' | 'REJEITADO' | 'EXPIRADO';
export type DecisionChannel = 'PRESENCIAL' | 'TELEFONE' | 'EMAIL' | 'WHATSAPP' | 'PORTAL';
export type OrderStatus =
  | 'ABERTA'
  | 'EM_DIAGNOSTICO'
  | 'AGUARDANDO_APROVACAO'
  | 'APROVADA'
  | 'EM_EXECUCAO'
  | 'AGUARDANDO_PECAS'
  | 'CONTROLO_QUALIDADE'
  | 'CONCLUIDA'
  | 'ENTREGUE'
  | 'CANCELADA';
export type Priority = 'BAIXA' | 'NORMAL' | 'ALTA' | 'URGENTE';
export type TaskStatus = 'PENDENTE' | 'EM_CURSO' | 'PAUSADA' | 'CONCLUIDA';

export interface ServiceCategory {
  id: string;
  name: string;
}

export interface CatalogItem {
  id: string;
  category: ServiceCategory | null;
  code: string;
  name: string;
  default_price: string;
  estimated_hours: string | null;
  is_active: boolean;
}

export interface DocumentLine {
  id: string;
  item_type: ItemType;
  item_type_label: string;
  service_item: string | null;
  /** Peça do inventário (linhas de peça). */
  part: string | null;
  part_sku: string | null;
  description: string;
  quantity: string;
  unit_price: string;
  discount: string;
  tax_rate: string;
  line_subtotal: string;
  line_tax: string;
  line_total: string;
}

/** Linha da OS: quanto da peça já saiu do stock. */
export interface OrderLine extends DocumentLine {
  issued_quantity: string;
}

export interface LineInput {
  item_type: ItemType;
  service_item?: string | null;
  part?: string | null;
  description?: string;
  quantity?: string;
  unit_price?: string;
  discount?: string;
}

interface Totals {
  subtotal: string;
  discount_total: string;
  tax_total: string;
  total: string;
}

interface PartyRefs {
  customer: { id: string; name: string; phone: string; nif: string };
  vehicle: { id: string; plate: string; make: string; model: string };
}

export interface Quote extends Totals, PartyRefs {
  id: string;
  number: string;
  revision: number;
  diagnostic: string | null;
  service_order: string | null;
  service_order_number: string | null;
  status: QuoteStatus;
  status_label: string;
  valid_until: string;
  created_at: string;
}

export interface QuoteDetail extends Quote {
  notes: string;
  items: DocumentLine[];
  sent_at: string | null;
  decided_at: string | null;
  decision_channel: DecisionChannel | '';
  decision_channel_label: string;
  decided_by_name: string;
  rejection_reason: string;
  /** Tipo do comprovativo da decisão; `null` se ainda não foi guardado. */
  decision_proof_content_type: string | null;
  /** Desconto em % do valor bruto. */
  discount_percent: string;
  discount_approval: DiscountApproval | '';
  discount_approval_label: string;
  discount_requested_by: string | null;
  discount_requested_at: string | null;
  discount_request_note: string;
  discount_decided_by: string | null;
  discount_decided_at: string | null;
  discount_decision_note: string;
  discount_approved_percent: string | null;
}

export type DiscountApproval = 'PENDENTE' | 'APROVADO' | 'REJEITADO';

export interface QuoteCreateInput {
  service_order?: string;
  diagnostic?: string;
  customer?: string;
  vehicle?: string;
  valid_until?: string;
  notes?: string;
  items?: LineInput[];
}

export type PartRequestStatus = 'PENDENTE' | 'VALIDADO' | 'RESERVADO' | 'SEM_STOCK' | 'ENTREGUE' | 'REJEITADO' | 'CANCELADO';

/** Pedido de peças de uma linha aprovada da OS. */
export interface PartRequest {
  id: string;
  service_order: string;
  order_number: string;
  vehicle_plate: string;
  item: string;
  description: string;
  part: string | null;
  part_sku: string | null;
  part_location: string;
  part_unit: string;
  stock_quantity: string | null;
  task: string | null;
  task_title: string | null;
  /** Pedido de compra que repõe a falta de stock. */
  purchase_order: string | null;
  purchase_order_number: string | null;
  quantity: string;
  status: PartRequestStatus;
  status_label: string;
  note: string;
  status_note: string;
  requested_by: string | null;
  created_at: string;
  validated_by: string | null;
  validated_at: string | null;
  reserved_by: string | null;
  reserved_at: string | null;
  delivered_by: string | null;
  delivered_at: string | null;
  closed_at: string | null;
}

export interface OrderTask {
  id: string;
  service_order: string;
  order_number: string;
  vehicle_plate: string;
  mechanic: { id: string; full_name: string; user_id: string | null };
  title: string;
  status: TaskStatus;
  status_label: string;
  estimated_hours: string | null;
  worked_hours: string;
  running_since: string | null;
  started_at: string | null;
  finished_at: string | null;
  notes: string;
}

export interface OrderHistoryEntry {
  from_status: string;
  from_label: string;
  to_status: OrderStatus;
  to_label: string;
  changed_by: string | null;
  reason: string;
  created_at: string;
}

export interface ServiceOrder extends Totals, PartyRefs {
  id: string;
  number: string;
  diagnostic: string | null;
  status: OrderStatus;
  status_label: string;
  priority: Priority;
  priority_label: string;
  responsible: { id: string; full_name: string } | null;
  mileage_in: number;
  mileage_out: number | null;
  received_at: string;
  promised_at: string | null;
  completed_at: string | null;
  delivered_at: string | null;
  /** Recepção validada: dados e fotografias de entrada já não mudam. */
  reception_validated_at: string | null;
  /** Cobrança do documento em vigor (só nas listas; nulo sem documento). */
  billing?: { status: InvoiceStatus; balance: string; credit_authorized: boolean } | null;
}

export type FuelLevel = 'RESERVA' | 'QUARTER' | 'HALF' | 'THREE_QUARTERS' | 'FULL';

export interface ReceptionPhoto {
  id: string;
  service_order: string;
  caption: string;
  content_type: string;
  size: number;
  created_at: string;
}

/** Dados da recepção do veículo (editáveis até à validação). */
export interface ReceptionInput {
  customer_complaint?: string;
  fuel_level?: FuelLevel | '';
  condition_notes?: string;
  belongings?: string;
}

export interface ServiceOrderDetail extends ServiceOrder {
  customer_notes: string;
  internal_notes: string;
  customer_complaint: string;
  fuel_level: FuelLevel | '';
  fuel_level_label: string;
  condition_notes: string;
  belongings: string;
  reception_validated_by: string | null;
  reception_photos: ReceptionPhoto[];
  cancel_reason: string;
  /** Autorização da Direcção para avançar sem orçamento aprovado. */
  exceptional_start_reason: string;
  exceptional_start_by: string | null;
  exceptional_start_at: string | null;
  /** Inspecções do controlo de qualidade (mais antiga primeiro). */
  quality_checks: QualityCheck[];
  items: OrderLine[];
  tasks: OrderTask[];
  history: OrderHistoryEntry[];
  quotes: Quote[];
  allowed_transitions: OrderStatus[];
  worked_hours: string;
}

export interface QualityItem {
  label: string;
  ok: boolean;
  note?: string;
}

export interface QualityCheck {
  id: string;
  result: 'APROVADO' | 'REPROVADO';
  result_label: string;
  items: QualityItem[];
  road_test: boolean;
  notes: string;
  inspector: string | null;
  created_at: string;
}

export interface QualityCheckInput {
  approve: boolean;
  items: QualityItem[];
  notes?: string;
  road_test?: boolean;
  mileage_out?: number;
}

export interface OrderCreateInput extends ReceptionInput {
  diagnostic?: string;
  customer?: string;
  vehicle?: string;
  mileage_in?: number;
  mileage_override_reason?: string;
  priority?: Priority;
  promised_at?: string | null;
  responsible?: string | null;
  customer_notes?: string;
  internal_notes?: string;
}

// --- Inventário ----------------------------------------------------

export type Unit = 'UN' | 'L' | 'M' | 'KG' | 'JOGO';
export type MovementType =
  | 'ENTRADA'
  | 'SAIDA'
  | 'AJUSTE_POS'
  | 'AJUSTE_NEG'
  | 'DEVOLUCAO';
export type ToolCondition = 'OPERACIONAL' | 'EM_REPARACAO' | 'AVARIADA' | 'ABATIDA';
export type CountStatus = 'ABERTA' | 'FECHADA';

export interface InvPartRef {
  id: string;
  sku: string;
  name: string;
  unit: Unit;
}

export interface PartCategory {
  id: string;
  name: string;
}

export interface Part {
  id: string;
  category: PartCategory | null;
  sku: string;
  manufacturer_ref: string;
  name: string;
  brand: string;
  unit: Unit;
  unit_label: string;
  /** Stock actual (só leitura: resulta dos movimentos). */
  quantity: string;
  /** Só para o Administrador (permissão inventory.cost). */
  average_cost?: string;
  sale_price: string;
  min_stock: string;
  /** No mínimo ou abaixo dele. */
  low_stock: boolean;
  location: string;
  is_active: boolean;
}

/** O detalhe da peça tem a mesma forma que a listagem. */
export type PartDetail = Part;

export interface PartInput {
  category?: string | null;
  sku?: string;
  manufacturer_ref?: string;
  name?: string;
  brand?: string;
  unit?: Unit;
  sale_price?: string;
  min_stock?: string;
  location?: string;
  is_active?: boolean;
}

export interface StockMovement {
  id: string;
  part: InvPartRef;
  movement_type: MovementType;
  movement_type_label: string;
  quantity: string;
  signed_quantity: string;
  /** Só para o Administrador (permissão inventory.cost). */
  unit_cost?: string | null;
  balance_after: string;
  reference_type: string;
  reference_type_label: string;
  reference_id: string | null;
  reason: string;
  created_by: string | null;
  created_at: string;
  is_reversed: boolean;
}

export interface StockCount {
  id: string;
  status: CountStatus;
  status_label: string;
  notes: string;
  closed_at: string | null;
  created_at: string;
}

export interface StockCountLine {
  part: InvPartRef;
  expected_quantity: string;
  counted_quantity: string | null;
  difference: string | null;
}

export interface StockCountDetail extends StockCount {
  lines: StockCountLine[];
}

export interface Tool {
  id: string;
  code: string;
  name: string;
  condition: ToolCondition;
  condition_label: string;
  location: string;
  notes: string;
}

export interface ToolInput {
  code?: string;
  name?: string;
  condition?: ToolCondition;
  location?: string;
  notes?: string;
}

// --- Compras ------------------------------------------------------------------

export interface Supplier {
  id: string;
  name: string;
  nif: string;
  phone: string;
  email: string;
  contact_name: string;
  address: string;
  notes: string;
  is_active: boolean;
  created_at: string;
}

export type SupplierInput = Partial<Omit<Supplier, 'id' | 'created_at'>> & { name: string };

export type PurchaseStatus = 'RASCUNHO' | 'PENDENTE' | 'APROVADO' | 'PARCIAL' | 'RECEBIDO' | 'REJEITADO' | 'CANCELADO';

export interface PurchaseOrder {
  id: string;
  number: string;
  supplier: { id: string; name: string };
  status: PurchaseStatus;
  status_label: string;
  expected_date: string | null;
  total: string;
  created_at: string;
}

export interface PurchaseItem {
  id: string;
  part: string;
  part_sku: string;
  part_name: string;
  part_unit: string;
  quantity: string;
  unit_cost: string;
  received_quantity: string;
  part_requests: { id: string; order_number: string; quantity: string }[];
}

export interface GoodsReceipt {
  id: string;
  supplier_document: string;
  notes: string;
  received_by: string | null;
  created_at: string;
  lines: { part_name: string; quantity: string; unit_cost: string }[];
}

export interface PurchaseOrderDetail extends PurchaseOrder {
  notes: string;
  items: PurchaseItem[];
  receipts: GoodsReceipt[];
  created_by: string | null;
  submitted_by: string | null;
  submitted_at: string | null;
  decided_by: string | null;
  decided_at: string | null;
  decision_note: string;
}

export interface PurchaseLineInput {
  part: string;
  quantity: string;
  unit_cost?: string | null;
}

// --- Facturação interna e caixa ---------------------------------------------------

export type InvoiceStatus = 'EMITIDA' | 'PARCIAL' | 'PAGA' | 'ANULADA';
export type PaymentMethod = 'NUMERARIO' | 'MULTICAIXA' | 'TRANSFERENCIA' | 'OUTRO';

export interface Invoice {
  id: string;
  number: string;
  service_order: string;
  service_order_number: string;
  customer: string;
  customer_name: string;
  vehicle_plate: string;
  status: InvoiceStatus;
  status_label: string;
  total: string;
  paid_amount: string;
  balance: string;
  due_date: string | null;
  /** N.º da factura emitida no software certificado. */
  fiscal_number: string;
  credit_authorized: boolean;
  created_at: string;
}

export interface InvoiceLine {
  id: string;
  item_type: string;
  description: string;
  quantity: string;
  unit_price: string;
  discount: string;
  tax_rate: string;
  line_subtotal: string;
  line_tax: string;
  line_total: string;
}

export interface Payment {
  id: string;
  number: string;
  invoice: string;
  invoice_number: string;
  service_order_number: string;
  customer_name: string;
  amount: string;
  method: PaymentMethod;
  method_label: string;
  reference: string;
  notes: string;
  received_by: string | null;
  received_at: string;
  reversed_at: string | null;
  reversed_by: string | null;
  reversal_reason: string;
}

export interface InvoiceDetail extends Invoice {
  issuer_name: string;
  issuer_nif: string;
  issuer_address: string;
  customer_nif: string;
  customer_address: string;
  vehicle_description: string;
  subtotal: string;
  discount_total: string;
  tax_total: string;
  notes: string;
  issued_by: string | null;
  credit_reason: string;
  credit_authorized_by: string | null;
  credit_authorized_at: string | null;
  cancel_reason: string;
  cancelled_by: string | null;
  cancelled_at: string | null;
  replaces: string | null;
  replaces_number: string | null;
  replaced_by_number: string | null;
  lines: InvoiceLine[];
  payments: Payment[];
}

export interface Debt {
  customer_id: string;
  customer_name: string;
  invoices: number;
  overdue: number;
  total: string;
  paid: string;
  balance: string;
}

export interface CashSummary {
  date: string;
  methods: { method: PaymentMethod; method_label: string; count: number; received: string; reversed: string; net: string }[];
  received: string;
  reversed: string;
  net: string;
}

// --- Relatórios, RH e auditoria -----------------------------------------------------

export interface FinancialReport {
  invoices_issued: number;
  invoiced_total: string;
  invoices_cancelled: number;
  invoices_without_fiscal_number: number;
  methods: { method: PaymentMethod; method_label: string; received: string; reversed: string; net: string }[];
  received_net: string;
  debts_count: number;
  debts_total: string;
  debts_overdue: string;
}

export interface OrdersReport {
  opened: number;
  completed: number;
  delivered: number;
  delivered_total: string;
  cancelled: number;
  average_days_to_complete: number | null;
  open_by_status: { status: OrderStatus; status_label: string; count: number }[];
  quotes_created: number;
  quotes_approved: number;
  quotes_rejected: number;
  quote_approval_rate: number | null;
  quality_approved: number;
  quality_rejected: number;
}

export interface ProductivityRow {
  mechanic: string;
  name: string;
  tasks_completed: number;
  hours_worked: number;
  orders_delivered: number;
  labour: string;
  quality_rejections: number;
}

export interface InventoryReport {
  stock_value: string;
  active_parts: number;
  parts_below_min: number;
  consumed_cost: string;
  top_consumed: { part: string; sku: string; name: string; unit: string; quantity: string; cost: string }[];
  purchases_received: string;
  adjustment_losses: string;
  adjustment_gains: string;
}

export interface Compensation {
  id: string;
  user: string | null;
  mechanic: string | null;
  person: string;
  base_salary: string;
  commission_rate: string;
  valid_from: string;
  notes: string;
  created_by: string | null;
  created_at: string;
}

export interface StaffMember {
  kind: 'user' | 'mechanic';
  id: string;
  name: string;
  role: string;
  email: string;
  current: { id: string; base_salary: string; commission_rate: string; valid_from: string } | null;
}

export interface Payroll {
  year: number;
  month: number;
  rows: {
    compensation: string;
    name: string;
    role: string;
    email: string;
    base_salary: string;
    commission_rate: string;
    valid_from: string;
    orders: number;
    labour: string;
    commission: string;
    total: string;
  }[];
  base_total: string;
  commission_total: string;
  total: string;
}

export interface AuditLogEntry {
  id: string;
  created_at: string;
  actor_id: string | null;
  actor_email: string;
  action: string;
  entity_type: string;
  entity_id: string;
  changes: Record<string, unknown>;
  ip_address: string | null;
  user_agent: string;
}
