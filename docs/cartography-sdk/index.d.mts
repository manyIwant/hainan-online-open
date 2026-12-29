/** Haikou Cartography v1 — City API / SDK types. */
import type {RoadLanes, Intersection, Crossing, TrafficControl, TrafficFilters, Bounds as TrafficBounds} from './traffic/index.mjs';

export type Priority = 'P0'|'P1'|'P2';
export type Verification = 'mapped'|'held';
export type InteractionAction = 'shop'|'eat'|'drink'|'refuel'|'charge'|'park';
export type PlaceFlag =
  | 'long-last-metre'|'no-road-in-range'|'road-ambiguity'|'interaction-needs-review'
  | 'coincident-review'|'ambiguous-building'|'unclassified'|'canopy-not-plot'
  | 'restricted'|'cross-source-match'|'multiple-entrances'|'state-conflict'|'unavailable-tile';

export type XZ = [number, number];
export type LonLat = [number, number];
/** World XZ bounds `[minX, minZ, maxX, maxZ]`. */
export type Bounds = [number, number, number, number];

export interface Category {
  id: string;
  label: string;
  priority: Priority;
  minZoom: number;
}
export type LegendEntry = Category;

export interface ProviderRef {
  name?: string;
  url?: string;
  license?: string;
  update_time?: string;
  [k: string]: unknown;
}
export interface SourceRecord {
  dataset: 'osm'|'overture'|'atlas'|string;
  id: string;
  version: number | string | null;
  updated: string | null;
  license?: string | string[];
  lonLat: LonLat;
  category?: string | null;
  originalName?: string | null;
  taxonomy?: string | null;
  providers?: ProviderRef[];
  confidence?: number | null;
}

export interface RoadLink {
  id: string;
  name: string | null;
  nodes: [number, number];
  approach: XZ;
  distanceM: number;
  basis: 'projected-motor-road';
}
export interface FacadeLink {
  world: XZ;
  basis: 'inferred-road-facing-edge';
}
export interface BuildingLink {
  id: string;
  sourceId: string;
  distanceM: number;
  basis: 'contains'|'nearby';
  facade: FacadeLink | null;
}
export interface Entrance {
  kind: 'mapped-building-entrance';
  source: string;
  world: XZ;
}
export interface SiteShape {
  kind: 'roof'|'building'|'mapped-area';
  ring: XZ[];
  source: string;
  accessCandidates: {world: XZ; roadId: string; basis: 'inferred-service-boundary-crossing'}[];
}
export interface LegacyFuelLink {
  id: string;
  modelXZ: XZ;
  offsetM: number;
  approachXZ: XZ;
  basis: 'legacy-inferred-not-entrance';
}
export interface Interaction {
  action: InteractionAction | null;
  binding: 'proxy'|'none';
  world: XZ | null;
  radiusM: number | null;
  basis: 'game-rule'|'unbound';
}
export type InteractionState = Interaction;

export interface CityPlace {
  id: string;
  name: string | null;
  nameZh: string | null;
  nameEn: string | null;
  aliases: string[];
  category: string;
  subcategory: string | null;
  district: string;
  districtStatus: 'osm-working-boundary'|string;
  geometry: 'source-point'|'representative-point'|string;
  lonLat: LonLat;
  world: XZ;
  tileId: string;
  road: RoadLink | null;
  building: BuildingLink | null;
  entrance: Entrance | null;
  site: SiteShape | null;
  legacy: LegacyFuelLink | null;
  confidence: number | null;
  operatingStatus: 'open'|'closed'|'unknown'|string;
  updatedAt: string | null;
  verification: Verification;
  flags: string[];
  sources: SourceRecord[];
  interaction: Interaction;
}

export type PlaceSummary = Pick<CityPlace, 'id'|'name'|'aliases'|'category'|'district'|'world'|'tileId'|'verification'>;
export type SummaryWithDistance = PlaceSummary & {distanceM?: number};
export type DetailedWithDistance = CityPlace & {distanceM?: number};

export interface PlaceFilters {
  categories?: readonly string[];
  district?: string;
  limit?: number;
  zoom?: number;
  at?: readonly [number, number];
  includeHeld?: boolean;
}
export interface NearbyOptions {
  limit?: number;
  zoom?: number;
  includeHeld?: boolean;
}
export interface Cluster {
  id: string;
  world: XZ;
  count: number;
  counts: Record<string, number>;
  placeId: string | null;
}
export interface NavigationTarget {
  id: string;
  world: XZ;
  roadId: string;
  kind: 'projected-motor-road';
  destination: XZ;
  entrance: Entrance | null;
  lastMetres: number;
  flags: string[];
}
export interface UnlocatedFact {
  id: string;
  name: string | null;
  category: string | null;
  district: string | null;
  url: string | null;
  date: string | null;
  status: string | null;
  location: null;
  use: 'review-only';
}
export interface CityStats {
  bytes: number;
  reads: number;
  hits: number;
  evictions: number;
  places: number;
  totalTiles: number;
  cachedTiles: number;
  pending: number;
}
export interface CityOptions {
  baseURL?: string | URL;
  cacheTiles?: number;
  fetch?: (url: URL) => Promise<Response>;
}

export type CityErrorCode =
  | 'CRS_UNSUPPORTED'|'BAD_LON_LAT'|'BAD_POSITION'|'BAD_CATEGORIES'|'BAD_DISTRICT'
  | 'BAD_LIMIT'|'BAD_ZOOM'|'BAD_BOUNDS'|'BAD_TILE'|'BAD_ID'|'BAD_QUERY'|'BAD_RADIUS'
  | 'BAD_CACHE_SIZE'|'BAD_ROW'|'UNSUPPORTED_RELEASE'|'NETWORK'|'HTTP'|'HASH_MISMATCH'
  | 'PAYLOAD_MISMATCH'|'INVALID_DATA'|'WRONG_TILE'|'TILE_MEMBERSHIP'|'EPOCH_MISMATCH'
  | 'SAVE_INVALID'|'INTERFACE_UNAVAILABLE'|'INTERFACE_DISPOSED';

export declare class CityError extends Error {
  code: string;
  constructor(code: string, message?: string);
}

export function toWorld(lonLat: readonly [number, number], crs: 'WGS84'): XZ;
export function toWGS84(at: readonly [number, number]): LonLat;

export interface CityAPI {
  readonly version: number;
  readonly epoch: string;
  searchPlaces(query: string, opts?: PlaceFilters): SummaryWithDistance[];
  getNearbyPlaces(position: readonly [number, number], radius: number, categories?: readonly string[] | null, opts?: Omit<PlaceFilters, 'categories'>): SummaryWithDistance[];
  getPlacesInBounds(bounds: readonly [number, number, number, number], opts?: PlaceFilters): SummaryWithDistance[];
  getPlaceClusters(bounds: readonly [number, number, number, number], zoom: number, opts?: Omit<PlaceFilters, 'zoom'>): Cluster[];
  getPlacesInTile(id: string, opts?: PlaceFilters): Promise<SummaryWithDistance[]>;
  getPlaceById(id: string): Promise<CityPlace | null>;
  getPlaceCategories(): Category[];
  getPlaceEntrance(id: string): Promise<Entrance | null>;
  getPlaceInteractionState(id: string): Promise<InteractionState | null>;
  getNavigationTarget(id: string): Promise<NavigationTarget | null>;
  searchUnlocated(query?: string): Promise<UnlocatedFact[]>;
  getRoadLanes(id: number | string): Promise<RoadLanes | null>;
  getIntersectionSemantics(id: number | string): Promise<Intersection | null>;
  getCrossingsInBounds(bounds: TrafficBounds, filters?: TrafficFilters): Promise<Crossing[]>;
  getTrafficControlsInBounds(bounds: TrafficBounds, filters?: TrafficFilters): Promise<TrafficControl[]>;
  getStats(): CityStats;
}

export function createCityAPI(options?: CityOptions): Promise<CityAPI>;
export type {RoadLanes, Intersection, Crossing, TrafficControl, TrafficFilters} from './traffic/index.mjs';
