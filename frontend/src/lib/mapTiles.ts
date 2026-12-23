/**
 * The tile address for a map on a light or a dark page.
 *
 * The server hands out one address (backend/app/config.py), CARTO's dark map
 * unless its owner set another. CARTO serves the same map in light from the
 * same place, so on a light page that one is asked for. Any other address is
 * the owner's own choice of map and is used as it is.
 */
export function tilesFor(tileUrl: string, shown: 'light' | 'dark'): string {
  if (shown === 'dark') return tileUrl
  return tileUrl.replace(/^(https:\/\/(?:[^/]+\.)?basemaps\.cartocdn\.com\/(?:rastertiles\/)?)dark_/, '$1light_')
}
