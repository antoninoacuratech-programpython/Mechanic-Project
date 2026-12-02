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

export type Role =
  | 'OWNER'
  | 'ADMIN'
  | 'MANAGER'
  | 'RECEPTIONIST'
  | 'WORKSHOP_CHIEF'
  | 'MECHANIC'
  | 'FINANCE'
  | 'CUSTOMER';

export type StaffRole = Exclude<Role, 'CUSTOMER'>;

export type TenantStatus = 'EM_TESTE' | 'ACTIVA' | 'SUSPENSA' | 'CANCELADA';

// --- Sessão -----------------------------------------------------------------

export interface TenantSummary {
  id: string;
  trade_name: string;
  slug: string;
  status: TenantStatus;
}

export interface MembershipSummary {
  id: string;
  role: Role;
  role_label: string;
  all_workshops: boolean;
  tenant: TenantSummary;
  available: boolean;
}

export interface UserSummary {
  id: string;
  email: string;
  first_name: string;
  last_name: string;
  full_name: string;
  is_platform_admin: boolean;
}

export interface Session {
  user: UserSummary;
  active_membership: MembershipSummary | null;
  memberships: MembershipSummary[];
  requires_tenant_selection: boolean;
  permissions: string[];
}

export interface TokenResponse {
  access: string;
  access_expires_at: string;
  /** Apenas no mobile; na Web o refresh vai num cookie HttpOnly. */
  refresh?: string;
  session: Session;
}

export interface InvitationPreview {
  company: string;
  email: string;
  role: Role;
  role_label: string;
  has_account: boolean;
}

// --- Oficinas ---------------------------------------------------------------

export interface Workshop {
  id: string;
  name: string;
  code: string;
  address: string;
  province: string;
  municipality: string;
  phone: string;
  email: string;
  is_headquarters: boolean;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export type WorkshopInput = Pick<
  Workshop,
  'name' | 'code' | 'address' | 'province' | 'municipality' | 'phone' | 'email'
> & { is_headquarters?: boolean };

// --- Equipa e convites ------------------------------------------------------

export interface TeamMember {
  id: string;
  user: UserSummary;
  role: StaffRole;
  role_label: string;
  all_workshops: boolean;
  is_active: boolean;
  created_at: string;
}

export type InvitationStatus = 'PENDENTE' | 'ACEITE' | 'REVOGADO' | 'EXPIRADO';

export interface Invitation {
  id: string;
  email: string;
  role: StaffRole;
  role_label: string;
  all_workshops: boolean;
  status: InvitationStatus;
  expires_at: string;
  invited_by: string | null;
  accepted_at: string | null;
  revoked_at: string | null;
  created_at: string;
}

export interface CreatedInvitation extends Invitation {
  /** Só em desenvolvimento (DEBUG): link do convite, para testar sem e-mail. */
  dev_invite_link: string | null;
}

// --- Empresa e assinatura ---------------------------------------------------

export interface TenantSettings {
  currency: string;
  timezone: string;
  locale: string;
  default_vat_rate: string | null;
  allow_negative_stock: boolean;
  quote_validity_days: number;
}

export interface Company {
  id: string;
  legal_name: string;
  trade_name: string;
  nif: string;
  slug: string;
  status: TenantStatus;
  status_label: string;
  email: string;
  phone: string;
  settings: TenantSettings;
}

export interface Plan {
  id: string;
  code: string;
  name: string;
  monthly_price: string;
  trial_days: number;
  max_workshops: number | null;
  max_users: number | null;
  max_orders_month: number | null;
  max_storage_mb: number | null;
  is_active: boolean;
  created_at: string;
}

export type SubscriptionStatus = 'TRIAL' | 'ACTIVE' | 'PAST_DUE' | 'SUSPENDED' | 'CANCELLED';

export interface Subscription {
  id: string;
  plan: Plan;
  status: SubscriptionStatus;
  status_label: string;
  trial_ends_at: string | null;
  current_period_start: string | null;
  current_period_end: string | null;
  cancelled_at: string | null;
}

export interface SubscriptionWithUsage extends Subscription {
  usage: Record<'max_workshops' | 'max_users' | 'max_orders_month' | 'max_storage_mb', number>;
}

export interface PlatformTenant {
  id: string;
  legal_name: string;
  trade_name: string;
  nif: string;
  slug: string;
  status: TenantStatus;
  status_label: string;
  email: string;
  phone: string;
  subscription: Subscription | null;
  created_at: string;
}

// --- Clientes (Fase 3) ------------------------------------------------------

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

// --- Veículos (Fase 3) ------------------------------------------------------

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

// --- Mecânicos (Fase 3) -----------------------------------------------------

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
  workshop: { id: string; name: string; code: string };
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
  workshop?: string;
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

// --- Agendamentos (Fase 3) ----------------------------------------------------

export type AppointmentStatus =
  | 'AGENDADO'
  | 'CONFIRMADO'
  | 'EM_ATENDIMENTO'
  | 'CONCLUIDO'
  | 'CANCELADO'
  | 'NAO_COMPARECEU';

export interface Appointment {
  id: string;
  workshop: { id: string; name: string };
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
  workshop?: string;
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

// --- Diagnósticos (Fase 3) ----------------------------------------------------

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
  workshop: { id: string; name: string };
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
  workshop?: string;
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

// --- Orçamentos e OS (Fase 3) -------------------------------------------------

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

export interface CatalogItem {
  id: string;
  category: { id: string; name: string } | null;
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
  /** Peça do inventário (linhas de peça; RF-SOR-10). */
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
  workshop: { id: string; name: string; code: string };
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
}

export interface QuoteCreateInput {
  service_order?: string;
  diagnostic?: string;
  workshop?: string;
  customer?: string;
  vehicle?: string;
  valid_until?: string;
  notes?: string;
  items?: LineInput[];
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
}

export interface ServiceOrderDetail extends ServiceOrder {
  customer_notes: string;
  internal_notes: string;
  cancel_reason: string;
  items: OrderLine[];
  tasks: OrderTask[];
  history: OrderHistoryEntry[];
  quotes: Quote[];
  allowed_transitions: OrderStatus[];
  worked_hours: string;
}

export interface OrderCreateInput {
  diagnostic?: string;
  workshop?: string;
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

// --- Inventário (Fase 4.1) ----------------------------------------------------

export type Unit = 'UN' | 'L' | 'M' | 'KG' | 'JOGO';
export type MovementType =
  | 'ENTRADA'
  | 'SAIDA'
  | 'AJUSTE_POS'
  | 'AJUSTE_NEG'
  | 'TRANSF_SAIDA'
  | 'TRANSF_ENTRADA'
  | 'DEVOLUCAO';
export type ToolCondition = 'OPERACIONAL' | 'EM_REPARACAO' | 'AVARIADA' | 'ABATIDA';
export type CountStatus = 'ABERTA' | 'FECHADA';

export interface InvWorkshopRef {
  id: string;
  name: string;
  code: string;
}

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
  average_cost: string;
  sale_price: string;
  min_stock: string;
  is_active: boolean;
  total_quantity: string | null;
}

export interface StockLevel {
  id: string;
  part: InvPartRef;
  workshop: InvWorkshopRef;
  quantity: string;
  min_stock: string | null;
  effective_min: string | null;
  location: string;
}

export interface PartDetail extends Part {
  levels: StockLevel[];
}

export interface PartInput {
  category?: string | null;
  sku?: string;
  manufacturer_ref?: string;
  name?: string;
  brand?: string;
  unit?: Unit;
  sale_price?: string;
  min_stock?: string;
  is_active?: boolean;
}

export interface StockMovement {
  id: string;
  workshop: InvWorkshopRef;
  part: InvPartRef;
  movement_type: MovementType;
  movement_type_label: string;
  quantity: string;
  signed_quantity: string;
  unit_cost: string | null;
  balance_after: string;
  reference_type: string;
  reference_type_label: string;
  reference_id: string | null;
  transfer_group_id: string | null;
  reason: string;
  created_by: string | null;
  created_at: string;
  is_reversed: boolean;
}

export interface StockCount {
  id: string;
  workshop: InvWorkshopRef;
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
  workshop: InvWorkshopRef;
  code: string;
  name: string;
  condition: ToolCondition;
  condition_label: string;
  location: string;
  notes: string;
}

export interface ToolInput {
  workshop?: string;
  code?: string;
  name?: string;
  condition?: ToolCondition;
  location?: string;
  notes?: string;
}
