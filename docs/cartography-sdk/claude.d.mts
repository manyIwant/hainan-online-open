import type {CityAPI} from './index.mjs';

/** Legacy compatibility provider (maps to 'place'/'fuel'/'food'); prefer interface.mjs for full integration. */
export function mapProvider(api: CityAPI, original?: (q: string, x: number, z: number, home: boolean) => unknown[]): (q: string, x: number, z: number, home: boolean) => unknown[];
