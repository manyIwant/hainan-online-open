/** All distances are in metres. X east, Z south. Missing or unverified facts are null. */
export type Evidence = 'A'|'B'|'C';
export type Bounds = readonly [number,number,number,number] | {minX:number;minZ:number;maxX:number;maxZ:number};
export type WayId = `way/${number}`;
export type NodeId = `node/${number}`;
export type JunctionId = NodeId | `omr/${number}`;
export type Direction = 'forward' | 'reverse' | 'both';
export type XZ = [number,number];
type Tags = Partial<Record<string,string>>;
interface Position {
  x:number; z:number; tileId:string; tileAvailable:boolean; district:string|null;
}
export interface RoadLanes {
  id:WayId; sourceId:WayId; name:string|null; district:string; crossesBoundary:boolean;
  version:number; updatedAt:string;
  mapped:{evidence:'A';tags:Tags;lanes:number|null;direction:Direction|null;turnLanes:string|null;busLanes:string|null};
  directionalLanes:{evidence:'B';forward:number;reverse:number;basis:'lanes+oneway'} | null;
  profile:{evidence:'C';lanes:number;sidewalkMaxWidthM:number;cycleWidthM:number;medianM:number;
    pairedCarriageway:boolean;split:boolean;template:number}|null;
  runtime:{sourceId:string;roadClass:string;widthM:number;oneway:boolean;direction:Direction|null;
    order:'forward'|'reverse'|null;bridge:boolean;tunnel:boolean;motorSegments:number;
    totalShapeSegments:number;junctions:JunctionId[];geometryTiles:string[];maxMatchedOffsetM:number|null}|null;
  conflicts:('direction'|'lane_count')[];
}
export interface Intersection extends Position {
  id:JunctionId; evidence:'B'|'C';sourceId:string;kind:'intersection'|'transition';
  /** Negative neighbor numbers and those >= 1e12 are internal OMR vertices; never format them as external OSM IDs. */
  arms:{roadId:WayId;neighbor:number;edgeIndex:number;enters:boolean;exits:boolean}[];
  restrictions:{from:number;to:number;via:number;rule:string;id:string}[];
  mappedControlId:NodeId|null;rawPositionDeltaM:number|null;
}
interface Feature extends Position { id:string; sourceId:string; evidence:Evidence }
interface RawFeature extends Feature { evidence:'A'; version:number;updatedAt:string }
interface RawPoint extends RawFeature { lon:number; lat:number; tags:Tags; roadIds:WayId[] }
interface Generated extends Feature { evidence:'C';ownerTile:string; vector:XZ }
interface CrossingLinks {
  marking:'zebra'|'unmarked'|'marked'|null;
  connections:{evidence:'B';sharedNodes:{nodeId:NodeId;motorRoads:WayId[];footways:WayId[];sidewalks:WayId[]}[]};
}
export type Crossing =
  | (RawPoint & CrossingLinks & {kind:'crossing'})
  | (RawFeature & CrossingLinks & {kind:'crossing_path';tags:Tags;path:XZ[];nodeIds:NodeId[]})
  | (Generated & {kind:'zebra';lengthM:number;spanM:number});
export type TrafficControl =
  | (RawPoint & {kind:'traffic_signal'|'mini_roundabout'|'bus_stop'})
  | (RawFeature & {kind:'restriction';roadIds:[WayId,WayId];via:NodeId;rule:string})
  | (Feature & {evidence:'B';kind:'stop_link';ownerTile:string;roadIds:[WayId];proxyId:string;offsetM:number})
  | (Generated & {kind:'stop_proxy';roadIds:[WayId];generatorId:string;mappedId:NodeId|null})
  | (Generated & {kind:'stop_line'|'arrow_straight'|'arrow_left'|'arrow_right';lengthM:number;spanM:number})
  | (Generated & {kind:'vehicle_head'|'pedestrian_head';reachM:number;phaseCode:number});
export interface TrafficFilters {
  evidence?:readonly Evidence[];kinds?:readonly (TrafficControl|Crossing)['kind'][];limit?:number;district?:string;
}
export interface TrafficOptions {
  baseURL?:string|URL;fetch?:(url:URL)=>Promise<Response>;cacheTiles?:number;
}
export interface Traffic {
  getRoadLanes(id:number|string):Promise<RoadLanes|null>;
  getIntersectionSemantics(id:number|string):Promise<Intersection|null>;
  getCrossingsInBounds(bounds:Bounds,filters?:TrafficFilters):Promise<Crossing[]>;
  getTrafficControlsInBounds(bounds:Bounds,filters?:TrafficFilters):Promise<TrafficControl[]>;
  getTrafficSources():Promise<Record<Evidence,Record<string,string>>>;
  getTrafficStats():{requests:number;hits:number;coalesced:number;bytes:number;cached:number;inFlight:number};
}
export function createTraffic(options?:TrafficOptions):Traffic;
