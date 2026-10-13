export interface BusinessType {
  key: string;
  label: string;
}

export interface AnalyzeRequest {
  lat: number;
  lng: number;
  radius_m: number;
  business_type: string;
  custom_business_label?: string | null;
  rent_override_per_m2?: number | null;
  rentable_area_m2?: number | null;
  has_renovation?: boolean;
}

export type PointCategory = "competitor" | "infra" | "transport" | "office" | "cadastre";
export type PointSource = "2gis" | "osm" | "nspd";

export interface MapPointDto {
  lat: number;
  lng: number;
  name: string;
  category: PointCategory;
  source: PointSource;
  distance_m?: number | null;
  rating?: number | null;
  review_count?: number | null;
}

export type RentSource = "reference_table" | "user_override" | "distance_estimate" | "citywide_default";

export interface Metrics {
  population_estimate: number;
  residential_buildings_count: number;
  office_buildings_count: number;
  office_audience_estimate: number;
  competitors_count: number;
  competitors_density_per_km2: number;
  infra_points_count: number;
  transit_stops_count: number;
  road_length_m: number;
  rent_per_m2_month: number;
  rent_source: RentSource;
  typical_area_m2: number;
  area_source: "user_provided" | "business_type_default";
  has_renovation: boolean;
  estimated_monthly_rent: number;
  estimated_startup_cost: number;
  footfall_score: number;
  competition_score: number;
  accessibility_score: number;
  affordability_score: number;
  cadastral_objects_count: number | null;
  cadastral_total_declared_area_m2: number | null;
  nearest_transit_distance_m: number | null;
}

export interface DataQuality {
  competitors_source: "2gis" | "osm_fallback";
  infra_source: "2gis" | "osm_fallback";
  cadastre_available: boolean;
  warnings: string[];
}

export interface GeocodeResult {
  display_name: string;
  lat: string;
  lon: string;
}

export interface LatLng {
  lat: number;
  lng: number;
}

export interface CandidatePoint {
  id: string;
  lat: number;
  lng: number;
  label: string;
  /** undefined — ещё не запрашивался, null — запрос не удался, string — адрес найден. */
  address?: string | null;
}

export type AreaBoundary =
  | { type: "polygon"; rings: LatLng[][] }
  | { type: "circle"; center: LatLng; radiusM: number };

export interface AnalyzeResponse {
  metrics: Metrics;
  points: MapPointDto[];
  llm_summary: string;
  data_quality: DataQuality;
  cached: boolean;
}

export interface User {
  email: string;
  display_name: string;
}

export interface ScoringProfileWeights {
  footfall: number;
  competition: number;
  accessibility: number;
  affordability: number;
}

export interface ScoringProfileConstraints {
  max_rent_per_m2?: number | null;
  max_competitors_count?: number | null;
  min_population_estimate?: number | null;
  max_estimated_startup_cost?: number | null;
  max_nearest_transit_distance_m?: number | null;
}

export interface ScoringProfileIn {
  name: string;
  weights: ScoringProfileWeights;
  constraints: ScoringProfileConstraints;
}

export interface ScoringProfile extends ScoringProfileIn {
  id: number;
}

export interface ComparisonPointIn {
  lat: number;
  lng: number;
  label: string;
}

export interface ComparisonCreateRequest {
  business_type: string;
  custom_business_label?: string | null;
  radius_m: number;
  rentable_area_m2?: number | null;
  has_renovation?: boolean;
  rent_override_per_m2?: number | null;
  profile_id?: number | null;
  points: ComparisonPointIn[];
}

export type ComparisonPointState = "queued" | "running" | "done" | "error";

export interface ComparisonPointStatus {
  id: number;
  lat: number;
  lng: number;
  label: string;
  status: ComparisonPointState;
  result: AnalyzeResponse | null;
  error_message: string | null;
  overall_score: number | null;
  violations: string[];
}

export interface ComparisonStatus {
  id: number;
  status: "queued" | "running" | "done";
  profile_id: number | null;
  radius_m: number;
  points: ComparisonPointStatus[];
  summary: string | null;
}

export interface ComparisonSummary {
  id: number;
  status: "queued" | "running" | "done";
  business_type: string;
  custom_business_label: string | null;
  created_at: number;
  point_count: number;
}
