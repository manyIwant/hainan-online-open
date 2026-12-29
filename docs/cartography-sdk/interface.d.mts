import type {CityAPI, CityPlace, Category, Entrance, InteractionState, NavigationTarget, XZ, PlaceFilters, SummaryWithDistance} from './index.mjs';

export declare const INTERFACE_PLACE_PREFIX: 'cartography:';
export declare const KIND_TO_MAP: Readonly<Record<string, string>>;
export declare const LEGEND_STYLE: Readonly<Record<string, {color: string; glyph: string; group: string}>>;

export interface InterfacePlace {
  id: string;
  name: string;
  en: string;
  x: number;
  z: number;
  kind: string;
  teleport: false;
  order: number;
  arrivalRadius: number;
  cartography: {
    id: string;
    category: string;
    subcategory: string | null;
    label: string;
    district: string | null;
    tileId: string | null;
    verification: string;
  };
}
export interface InterfaceLegendItem extends Category {
  color: string;
  glyph: string;
  group: string;
  mapKind: string;
}
export interface CanInteractResult {
  allowed: boolean;
  binding: string;
  action: string | null;
  world?: XZ | null;
  radiusM?: number | null;
  reason: string;
  note?: string;
}
export interface PlaceDetails {
  place: CityPlace;
  id: string;
  name: string;
  displayName: string;
  label: string;
  wgs84: [number, number];
  world: XZ;
  entrance: Entrance | null;
  road: CityPlace['road'];
  building: CityPlace['building'];
  navigation: NavigationTarget | null;
  interaction: InteractionState | null;
  canInteract: CanInteractResult;
}
export interface NavigateResponse {
  ok: boolean;
  reason?: 'NO_ROAD_TARGET';
  placeId?: string;
  place?: InterfacePlace;
  target?: NavigationTarget;
  handsetTarget?: {id: string; name: string; point: XZ; x: number; z: number; metres: number};
  details?: {world: XZ; entrance: Entrance | null};
}

export function mapKindOf(p: {category: string}): string;
export function toInterfacePlace(p: Partial<CityPlace> & {id: string; category: string; world: XZ}, label?: string | null, index?: number, orderBase?: number): InterfacePlace;
export function createInterfaceSearch(api: CityAPI, opts?: {orderBase?: number; limit?: number; categories?: string[]}): (q: string, x: number, z: number, home?: boolean) => InterfacePlace[];
export function legendFor(api: CityAPI): InterfaceLegendItem[];
export interface HandsetTargetInput {
  point?: XZ;
  world?: XZ;
  name?: string | null;
  metres?: number;
}
export interface HandsetModel {
  mapRoads: (bounds: [number, number, number, number]) => Array<{a: XZ; b: XZ; width?: number; name?: string; kind?: string}>;
  here: {x: number; z: number; yaw?: number} | null;
  places: Array<{x: number; z: number; name: string; kind: string; cityPlaceId: string; category: string}>;
  clusters: import('./index.mjs').Cluster[];
  target?: {point: XZ; name?: string; metres?: number};
  vehicle?: unknown;
  route?: XZ[];
}
export function createOverviewRoads(source: unknown): (bounds: [number, number, number, number]) => Array<{a: XZ; b: XZ; width: number; name?: string; kind?: string}>;
export function toHandsetMap(api: CityAPI, bounds: [number, number, number, number], opts?: {here?: HandsetModel['here']; targetPlace?: HandsetTargetInput | null; zoom?: number; categories?: string[]; limit?: number; mapRoads?: HandsetModel['mapRoads']; vehicle?: unknown}): HandsetModel;
export function canInteractPlace(p: CityPlace | null | undefined): CanInteractResult;

export interface InterfaceAttachment {
  ok: true;
  api: CityAPI;
  search(query: string, opts?: Omit<PlaceFilters, 'includeHeld'>): SummaryWithDistance[];
  getLegend(): InterfaceLegendItem[];
  nearbyFuel(position?: [number, number] | {x: number; z: number} | null, radius?: number, opts?: {includeCharge?: boolean; limit?: number}): SummaryWithDistance[];
  getDetails(id: string): Promise<PlaceDetails | null>;
  canInteract(placeId: string): Promise<CanInteractResult>;
  navigate(placeId: string, opts?: {open?: boolean}): Promise<NavigateResponse>;
  setHandsetDestination(placeId: string): Promise<NavigateResponse>;
  handsetMap(bounds: [number, number, number, number], opts?: {here?: HandsetModel['here']; target?: HandsetTargetInput | null; zoom?: number; categories?: string[]; limit?: number; mapRoads?: HandsetModel['mapRoads']; vehicle?: unknown}): HandsetModel;
  mapProvider(q: string, x: number, z: number, home?: boolean): InterfacePlace[];
  appendInteractionTargets(list: unknown[], at: {x: number; y?: number; z: number; constructor: new (x: number, y: number, z: number) => unknown}, opts?: {onSelect?: (id: string, c: CanInteractResult) => void; max?: number}): Promise<unknown[]>;
  disable(): void;
  enable(): void;
  dispose(): void;
}
export function attachInterface(api: CityAPI, opts?: {ui?: unknown; state?: unknown; hi?: unknown; orderBase?: number; limit?: number; onError?: (e: unknown) => void}): InterfaceAttachment;
