export type UserRole = 'farmer' | 'lab' | 'collection_agent' | 'buyer' | 'transport' | 'expert' | 'admin';

export interface User {
  id: number;
  email: string;
  phone?: string;
  full_name: string;
  role: UserRole;
  preferred_language: string;
  state?: string;
  district?: string;
  latitude?: number;
  longitude?: number;
  is_verified: boolean;
  is_demo: boolean;
  location_consent: boolean;
  memory_consent: boolean;
}

export interface FieldItem {
  id: number;
  farmer_id: number;
  name: string;
  area_acres: number;
  soil_type: string;
  irrigation_type: string;
  water_availability: string;
  state: string;
  district: string;
  latitude: number;
  longitude: number;
  boundary_geojson?: any;
  current_crop?: string;
  latest_n?: number;
  latest_p?: number;
  latest_k?: number;
  latest_ph?: number;
  latest_oc?: number;
  soil_data_source: string;
}

export interface QueuedOfflineAction {
  id: string;
  endpoint: string;
  method: string;
  body: any;
  createdAt: string;
  label: string;
}
