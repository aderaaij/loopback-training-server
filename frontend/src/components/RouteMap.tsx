import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import { useEffect, useRef } from 'react'
import { useAppearance } from '../lib/appearance'
import { tilesFor } from '../lib/mapTiles'
import { useRuntimeConfig } from '../lib/queries'
import type { RoutePoint } from '../lib/types'

/**
 * GPS polyline over map tiles (external tile fetch — the one network
 * dependency this self-hosted app has, flagged in the brief). The tile source
 * is runtime config from the server (`GET /api/config`); if that
 * request fails the route is still drawn, just without a tile layer.
 *
 * The route is SVG and takes its colours from the theme's variables, so it
 * follows a change by itself. The tiles are pictures: they are fetched again
 * when the page turns light or dark, with the map left where it was.
 */
export function RouteMap({ points }: { points: RoutePoint[] }) {
  const elRef = useRef<HTMLDivElement>(null)
  const mapRef = useRef<L.Map | null>(null)
  const layerRef = useRef<L.TileLayer | null>(null)
  const { shown } = useAppearance()
  const { data, isPending } = useRuntimeConfig()
  const tiles = data?.map

  useEffect(() => {
    const el = elRef.current
    // Wait for the config so the tile layer uses the server's URL from the start.
    if (!el || points.length < 2 || mapRef.current || isPending) return

    // Cap polyline size — routes can be thousands of points.
    const step = Math.max(1, Math.floor(points.length / 600))
    const coords = points
      .filter((_, i) => i % step === 0 || i === points.length - 1)
      .map((p) => [p.latitude, p.longitude] as [number, number])

    const map = L.map(el, { zoomControl: false, attributionControl: true, scrollWheelZoom: false })
    if (tiles) {
      // Its address is set below, for the mode the page is in.
      layerRef.current = L.tileLayer('', {
        maxZoom: 19,
        subdomains: tiles.subdomains,
        attribution: tiles.attribution,
      }).addTo(map)
    }

    const line = L.polyline(coords, { color: 'var(--accent)', weight: 4, opacity: 0.95 }).addTo(map)
    map.fitBounds(line.getBounds().pad(0.18))
    L.circleMarker(coords[0], {
      radius: 6,
      color: 'var(--card-deep)',
      fillColor: 'var(--green)',
      fillOpacity: 1,
      weight: 2,
    }).addTo(map)
    L.circleMarker(coords[coords.length - 1], {
      radius: 6,
      color: 'var(--card-deep)',
      fillColor: 'var(--accent)',
      fillOpacity: 1,
      weight: 2,
    }).addTo(map)

    mapRef.current = map
    const t = setTimeout(() => map.invalidateSize(), 80)

    return () => {
      clearTimeout(t)
      map.remove()
      mapRef.current = null
      layerRef.current = null
    }
  }, [points, tiles, isPending])

  useEffect(() => {
    if (tiles) layerRef.current?.setUrl(tilesFor(tiles.tileUrl, shown))
  }, [points, tiles, isPending, shown])

  return <div ref={elRef} className="route-map" />
}
