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

export interface AnalyzeResponse {
  metrics: Metrics;
  points: MapPointDto[];
  llm_summary: string;
  data_quality: DataQuality;
  cached: boolean;
}
