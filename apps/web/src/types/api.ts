export type UserRole =
  | 'ADMIN'
  | 'MANAGER'
  | 'TECHNICIAN'
  | 'FARM_WORKER'

export interface UserProfile {
  id: string
  organization_id: string
  team_id: string | null
  full_name: string
  email: string
  roles: UserRole[]
}

export interface TokenResponse {
  access_token: string
  refresh_token: string
  token_type: 'bearer'
  expires_in: number
}

export interface Farm {
  id: string
  team_id: string
  name: string
  city: string | null
  state: string | null
}

export interface PoultryHouse {
  id: string
  farm_id: string
  name: string
  capacity: number | null
}

export interface Flock {
  id: string
  code: string
  placed_at: string
  initial_bird_count: number
  poultry_house_id: string
  poultry_house_name: string
  farm_id: string
  farm_name: string
}

export interface AnalyticsTrendPoint {
  date: string
  record_count: number
  mortality_count: number | null
  cull_count: number | null
}

export interface AnalyticsTrends {
  start_date: string
  end_date: string
  points: AnalyticsTrendPoint[]
}

export interface DashboardData {
  as_of: string
  scope: { organization_id: string; team_id: string | null; farm_count: number; active_flock_count: number }
  records: { received: number; pending: number }
  mortality_count: number | null
  cull_count: number | null
  open_alerts: number
  critical_alerts: number
  open_occurrences: number
}

export interface DailyRecordPayload {
  flock_id: string
  poultry_house_id: string
  record_date: string
  mortality_count: number
  cull_count: number
  source: 'APP'
  confirmation_status: 'DRAFT' | 'CONFIRMED'
  client_generated_id: string
  idempotency_key: string
}


export interface DailyRecord extends DailyRecordPayload {
  id: string
  organization_id: string
  estimated_live_birds: number | null
  created_by: string
  created_at: string
  updated_at: string
}

export interface Occurrence {
  id: string
  farm_id: string
  farm_name: string
  poultry_house_id: string | null
  poultry_house_name: string | null
  flock_id: string | null
  flock_code: string | null
  category: 'birds' | 'feed' | 'equipment' | 'other'
  status: string
  description: string
  created_by_name: string
  created_at: string
}

export interface NotificationItem {
  id: string
  type: string
  category: string
  title: string
  description: string
  severity: string
  created_at: string
  read_at: string | null
  acknowledged_at: string | null
  action_url: string | null
}

export interface FeedType {
  id: string
  name: string
  code: string
  unit: string
}

export interface FeedingProgram {
  id: string
  name: string
  source: string
  version: number
}

export interface FeedingPhase {
  id: string
  feeding_program_id: string
  feed_type_id: string
  name: string
  start_age_days: number
  end_age_days: number
  expected_daily_consumption_per_bird_kg: string
}

export interface FeedForecast {
  id: string
  period_start: string
  period_end: string
  estimated_live_birds: number
  expected_daily_consumption_per_bird_kg: string
  projected_requirement_kg: string
  available_stock_kg: string
  projected_shortage_kg: string
  daily_requirement_kg: string | null
  estimated_stock_days: string | null
  projected_depletion_date: string | null
  calculated_at: string
  parameters: Record<string, unknown>
}

export interface FeedInventory {
  id: string
  farm_id: string
  feed_type_id: string
  available_stock_kg: string
  safety_stock_kg: string
  last_counted_at: string | null
}

export interface AssistantResponse {
  intent: string
  parameters: Record<string, unknown>
  confidence: number
  response: string
  data: Record<string, unknown>
  requires_confirmation: boolean
}

export interface AlertItem {
  id: string
  team_id: string | null
  farm_id: string | null
  poultry_house_id: string | null
  flock_id: string | null
  rule_id: string
  severity: 'INFO' | 'ATTENTION' | 'HIGH' | 'CRITICAL'
  category: string
  title: string
  description: string
  status: string
  requires_acknowledgement: boolean
  acknowledged_at: string | null
  resolved_at: string | null
  metadata: Record<string, unknown>
  created_at: string
}

export interface TechnicalVisit {
  id: string
  farm_id: string
  technician_id: string
  scheduled_for: string
  status: 'SCHEDULED' | 'IN_PROGRESS' | 'COMPLETED' | 'CANCELLED'
  notes: string | null
  created_by: string
}

export interface ActionPlan {
  id: string
  occurrence_id: string | null
  title: string
  description: string
  responsible_id: string
  due_at: string | null
  status: 'OPEN' | 'IN_PROGRESS' | 'COMPLETED' | 'CANCELLED'
  created_by: string
}

export interface AdminTeam {
  id: string
  name: string
  active: boolean
}

export interface AdminRole {
  id: string
  code: UserRole
  name: string
  permissions: string[]
}

export interface AdminUser {
  id: string
  team_id: string | null
  full_name: string
  email: string
  phone: string | null
  active: boolean
  locale: string
  timezone: string
  roles: UserRole[]
}

export interface FlockMetrics {
  bird_age_days: number
  transport_mortality: number
  cumulative_mortality: number
  cumulative_culls: number
  cumulative_losses: number
  withdrawn_birds: number
  estimated_live_birds: number
  mortality_percentage: string | null
  latest_weight_g: string | null
  latest_weight_date: string | null
  accumulated_gpd_g_day: string | null
  interval_gpd_g_day: string | null
  feed_delivered_kg: string | null
  feed_stock_kg: string | null
  feed_stock_measured_at: string | null
  feed_stock_data_quality: string | null
  feed_stock_level_index: number | null
  feed_stock_fill_percentage: string | null
  current_feed_type: string | null
  estimated_feed_consumed_kg: string | null
  apparent_feed_conversion: string | null
  estimated_feed_days_remaining: string | null
  projected_feed_depletion_date: string | null
  last_record_date: string | null
  pending_activities: number
  overdue_activities: number
}


export interface FieldFlock {
  id: string
  organization_id: string
  farm_id: string
  farm_name: string
  poultry_house_id: string
  poultry_house_name: string
  code: string
  production_type: string
  sex: 'MALE' | 'FEMALE' | 'MIXED'
  genetic_line: string | null
  placed_at: string
  placement_time: string | null
  hatch_date: string | null
  expected_withdrawal_date: string | null
  initial_bird_count: number
  received_bird_count: number | null
  initial_average_weight_g: string | null
  initial_feed_stock_kg: string | null
  breeder_farm: string | null
  breeder_flock: string | null
  hatchery: string | null
  source_location: string | null
  transport_reference: string | null
  driver_name: string | null
  vehicle_description: string | null
  vehicle_plate: string | null
  transport_mortality: number
  litter_type: string | null
  litter_condition: string | null
  notes: string | null
  status: string
  closed_at: string | null
  metrics: FlockMetrics
  priority_score?: number
  priority_reasons?: string[]
  latest_mortality?: number | null
  recent_mortality_average?: string | null
}

export interface FieldFarm {
  id: string
  name: string
  city: string | null
  state: string | null
  team_id: string
  team_name?: string
  active_flocks?: number
  houses?: PoultryHouse[]
  flocks?: FieldFlock[]
}

export interface TechnicianDashboard {
  role: 'TECHNICIAN'
  summary: {
    assigned_farms: number
    active_flocks: number
    estimated_live_birds: number
    missing_records: number
    overdue_activities: number
    open_occurrences: number
    cumulative_mortality: number
    cumulative_culls: number
    low_feed_stock: number
    pending_feed_requests: number
    activities_due_today: number
  }
  oldest_flock: FieldFlock | null
  youngest_flock: FieldFlock | null
  heaviest_flock: FieldFlock | null
  priority_flocks: FieldFlock[]
}

export interface ManagerDashboard {
  role: 'MANAGER'
  summary: {
    technicians: number
    farms: number
    estimated_live_birds: number
    pending_records: number
    urgent_items: number
  }
  technicians: Array<{
    technician_id: string
    technician_name: string
    farm_count: number
    active_flocks: number
    estimated_live_birds: number
    pending_records: number
    urgent_items: number
  }>
}

export interface FarmWorkerDashboard {
  role: 'FARM_WORKER'
  flocks: FieldFlock[]
  pending_activities: ScheduledActivity[]
}

export type FieldDashboard = TechnicianDashboard | ManagerDashboard | FarmWorkerDashboard

export interface TimelineEvent {
  id: string
  event_type: string
  title: string
  description: string | null
  occurred_at: string
  metadata: Record<string, unknown>
}

export interface WeightEntry {
  id: string
  measurement_date: string
  bird_age_days: number | null
  average_weight_g: string
  minimum_weight_g: string | null
  maximum_weight_g: string | null
  male_average_weight_g: string | null
  female_average_weight_g: string | null
  uniformity_percentage: string | null
  sample_size: number | null
  method: string | null
  notes: string | null
  source: string
}

export interface SiloItem {
  id: string
  name: string
  capacity_kg: string | null
  layer_count: number
  poultry_house_id: string | null
}

export interface FeedHistory {
  metrics: FlockMetrics
  deliveries: Array<{
    id: string
    feed_type: string
    quantity_kg: string
    scheduled_for: string
    delivered_at: string | null
    status: string
    document_reference: string | null
    notes: string | null
  }>
  stocks: Array<{
    id: string
    silo_id: string
    silo_name: string
    feed_type: string
    quantity_kg: string
    level_index: number | null
    fill_percentage: string | null
    layer_count: number
    measured_at: string
    measurement_method: string
    data_quality: string
    notes: string | null
  }>
  requests: Array<{
    id: string
    feed_type: string
    requested_quantity_kg: string
    current_stock_kg: string | null
    desired_delivery_date: string
    urgency: string
    status: string
    reason: string | null
    created_at: string
  }>
}

export interface ScheduledActivity {
  id: string
  title: string
  activity_type: string
  description?: string | null
  due_at: string
  priority: string
  status?: string
  execution_role?: 'TECHNICIAN' | 'FARM_WORKER'
  all_day?: boolean
  farm_name?: string
  flock_code?: string | null
  assigned_to?: string | null
  completion_notes?: string | null
}

export interface TechnicalDiaryEntry {
  id: string
  entry_type: string
  description: string
  findings: string | null
  actions_taken: string | null
  next_follow_up_at: string | null
  visibility: string
  created_at: string
}

export interface NecropsyRecord {
  id: string
  occurred_at: string
  bird_age_days: number
  reason: string
  birds_evaluated: number
  technical_conclusion: string | null
  samples_collected: string | null
  recommended_follow_up: string | null
  next_review_at: string | null
  responsible_user_id: string
  findings: Array<{
    id: string
    category: string
    description: string
    severity: string | null
  }>
}

export interface SwabRecord {
  id: string
  scheduled_for: string
  collected_at: string | null
  collection_type: string
  sample_count: number | null
  laboratory: string | null
  protocol_reference: string | null
  status: string
  result_reference: string | null
  notes: string | null
  responsible_user_id: string | null
}

export interface AgendaItem {
  id: string
  farm_id: string
  farm_name: string
  poultry_house_name: string | null
  flock_id: string | null
  flock_code: string | null
  activity_type: string
  title: string
  description: string | null
  due_at: string
  due_local: string
  assigned_to: string | null
  assigned_to_name: string | null
  status: 'PENDING' | 'IN_PROGRESS' | 'COMPLETED' | 'CANCELLED'
  priority: 'LOW' | 'NORMAL' | 'HIGH' | 'URGENT'
  execution_role: 'TECHNICIAN' | 'FARM_WORKER'
  all_day: boolean
  overdue: boolean
  completion_notes: string | null
  can_complete: boolean
  can_manage: boolean
}

export interface AgendaResponse {
  period: {
    start_date: string
    end_date: string
    timezone: string
  }
  summary: {
    total: number
    overdue: number
    due_today: number
    urgent: number
    completed: number
  }
  items: AgendaItem[]
}

export interface AgendaHistoryItem {
  id: string
  previous_status: string | null
  new_status: string
  previous_due_at: string | null
  new_due_at: string
  previous_priority: string | null
  new_priority: string
  reason: string
  changed_by: string
  changed_by_name: string | null
  created_at: string
}

export interface FeedCenterSummary {
  open_requests: number
  urgent_requests: number
  overdue_requests: number
  scheduled_deliveries: number
  deliveries_due_today: number
  low_stock: number
  stale_stock: number
}

export interface FeedCenterFarm {
  id: string
  name: string
}

export interface FeedCenterRequest {
  id: string
  farm_id: string
  farm_name: string
  poultry_house_name: string
  flock_id: string
  flock_code: string
  bird_age_days: number
  silo_id: string | null
  silo_name: string | null
  feed_type_id: string
  feed_type: string
  requested_quantity_kg: string
  current_stock_kg: string | null
  desired_delivery_date: string
  urgency: 'NORMAL' | 'ATTENTION' | 'URGENT'
  status: 'SUBMITTED' | 'RECEIVED' | 'UNDER_REVIEW' | 'SCHEDULED' | 'DELIVERED' | 'CANCELLED'
  reason: string | null
  requested_by: string
  requested_by_name: string | null
  reviewed_by_name: string | null
  created_at: string
  overdue: boolean
  linked_delivery_id: string | null
  delivery_status: string | null
  scheduled_for: string | null
  can_schedule: boolean
  can_review: boolean
  can_cancel: boolean
}

export interface FeedCenterDelivery {
  id: string
  farm_id: string
  farm_name: string
  flock_id: string | null
  flock_code: string | null
  poultry_house_name: string | null
  silo_id: string | null
  silo_name: string | null
  feed_type: string
  quantity_kg: string
  scheduled_for: string
  delivered_at: string | null
  status: 'SCHEDULED' | 'DELIVERED' | 'CANCELLED'
  source_reference: string | null
  document_reference: string | null
  notes: string | null
  can_confirm: boolean
}

export interface FeedCenterStock {
  id: string
  farm_id: string
  farm_name: string
  flock_id: string | null
  flock_code: string | null
  poultry_house_name: string | null
  silo_id: string
  silo_name: string
  capacity_kg: string | null
  feed_type: string
  quantity_kg: string
  stock_percentage: string | null
  measured_at: string
  measurement_method: string
  data_quality: string
  low_stock: boolean
  stale: boolean
  notes: string | null
}

export interface FeedCenterHistoryItem {
  id: string
  previous_status: string | null
  new_status: string
  note: string | null
  changed_by: string
  changed_by_name: string
  created_at: string
}

export interface FeedCenterResponse {
  role: UserRole
  summary: FeedCenterSummary
  low_stock_threshold_kg: string
  farms: FeedCenterFarm[]
  requests: FeedCenterRequest[]
  deliveries: FeedCenterDelivery[]
  stocks: FeedCenterStock[]
}
