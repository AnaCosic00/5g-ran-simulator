export type Reading = number | null;
export type Scenario = "default" | "demo";
export type Lifecycle = "running" | "stopped" | "paused";
export interface Config {
  time_step: number;
  minimum_rsrp_dbm: number;
  hysteresis_db: number;
  time_to_trigger_s: number;
  minimum_target_rsrp_dbm: number;
  reference_distance_m: number;
  reference_loss_db: number;
  path_loss_exponent: number;
  reference_signal_power_dbm: number;
  bandwidth_mhz: number;
  noise_dbm: number;
  efficiency: number;
  base_latency_ms: number;
}
export interface DeviceMetrics {
  ue_id: number;
  station_id: Reading;
  serving_rsrp_dbm: Reading;
  sinr_db: Reading;
  throughput_mbps: number;
  latency_ms: Reading;
}
interface Position {
  id: number;
  x: number;
  y: number;
}
export interface Device extends Position {
  velocity_x: number;
  velocity_y: number;
  connected_base_station_id: Reading;
  serving_rsrp_dbm: Reading;
  candidate_rsrp_dbm: Record<string, number>;
  pending_target_id: Reading;
  pending_elapsed_s: number;
  metrics: DeviceMetrics;
}
interface Means {
  average_rsrp_dbm: Reading;
  average_sinr_db: Reading;
  connected_devices: number;
}
export interface CellMetrics extends Means {
  station_id: number;
  max_capacity: number;
  load_percent: number;
  throughput_mbps: number;
}
export interface Cell extends Position {
  max_capacity: number;
  reference_signal_power_dbm: number;
  connected_device_ids: number[];
  metrics: CellMetrics;
}
export interface Network extends Means {
  total_devices: number;
  disconnected_devices: number;
  average_throughput_mbps: Reading;
  total_throughput_mbps: number;
  average_latency_ms: Reading;
  coverage_percent: number;
  total_handovers: number;
}
interface Clock {
  tick: number;
  timestamp_s: number;
}
export interface Snapshot extends Clock {
  devices: DeviceMetrics[];
  cells: CellMetrics[];
  network: Network;
}
export interface Handover extends Clock {
  ue_id: number;
  source_id: number;
  target_id: number;
  source_rsrp_dbm: number;
  target_rsrp_dbm: number;
}
export interface State extends Clock {
  scenario: Scenario;
  config: Config;
  devices: Device[];
  base_stations: Cell[];
  metrics: Network;
}
export interface Status extends Clock {
  status: Lifecycle;
  update_interval_s: number;
  connected_clients: number;
}
export interface Message extends State {
  type: "state";
  status: Lifecycle;
  update_interval_s: number;
  new_handovers: Handover[];
}
export type Command =
  | { action: "start"; body: { update_interval_s: number } }
  | { action: "resume" | "pause"; body?: never }
  | { action: "reset"; body: { scenario: Scenario } }
  | { action: "step"; body: { steps: number } }
  | { action: "config"; body: Config };
