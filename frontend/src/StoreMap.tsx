import { useEffect, useRef, useState } from 'react'
import type { Store } from './api'

type MapObject = { setCenter: (point: unknown) => void; panBy: (offset: { x: number; y: number }) => void; fitBounds: (bounds: unknown, options?: { top: number; right: number; bottom: number; left: number }) => void; destroy: () => void }
type MarkerObject = { setMap: (map: null) => void }
type Maps = {
  LatLng: new (lat: number, lng: number) => unknown
  LatLngBounds: new () => { extend: (point: unknown) => void }
  Map: new (el: HTMLElement, options: object) => MapObject
  Marker: new (options: object) => MarkerObject
  Event: { addListener: (target: MarkerObject, name: string, callback: () => void) => unknown }
}
declare global { interface Window { naver?: { maps: Maps }; navermap_authFailure?: () => void } }

const clientId = import.meta.env.VITE_NAVER_MAP_CLIENT_ID as string | undefined
let sdkPromise: Promise<Maps> | undefined
function loadMaps(): Promise<Maps> {
  if (window.naver?.maps) return Promise.resolve(window.naver.maps)
  if (!sdkPromise) {
    sdkPromise = new Promise<Maps>((resolve, reject) => {
      const script = document.createElement('script')
      script.src = `https://oapi.map.naver.com/openapi/v3/maps.js?ncpKeyId=${encodeURIComponent(clientId ?? '')}`
      script.onload = () => window.naver?.maps ? resolve(window.naver.maps) : reject(new Error('지도 로딩 실패'))
      script.onerror = () => reject(new Error('지도 로딩 실패'))
      document.head.appendChild(script)
    }).catch((error: unknown) => { sdkPromise = undefined; throw error })
  }
  return sdkPromise
}

export default function StoreMap({ stores, selected, onSelect }: { stores: Store[]; selected: Store | null; onSelect: (store: Store) => void }) {
  const container = useRef<HTMLDivElement>(null)
  const map = useRef<MapObject | null>(null)
  const [maps, setMaps] = useState<Maps | null>(null)
  const [failed, setFailed] = useState(false)
  const selectRef = useRef(onSelect)
  useEffect(() => { selectRef.current = onSelect }, [onSelect])
  useEffect(() => {
    if (!clientId) return
    let active = true
    window.navermap_authFailure = () => { if (active) setFailed(true) }
    loadMaps().then((sdk) => {
      if (!active || !container.current) return
      map.current = new sdk.Map(container.current, { center: new sdk.LatLng(37.5665, 126.978), zoom: 11, zoomControl: true })
      setMaps(sdk)
    }).catch(() => { if (active) setFailed(true) })
    return () => { active = false; map.current?.destroy(); map.current = null; delete window.navermap_authFailure }
  }, [])
  useEffect(() => {
    if (!maps || !map.current) return
    const visible = (selected ? [selected] : stores).filter((s) => s.lat !== null && s.lng !== null)
    const bounds = new maps.LatLngBounds()
    const markers = visible.map((store) => {
      const position = new maps.LatLng(store.lat!, store.lng!)
      bounds.extend(position)
      const marker = new maps.Marker({ map: map.current, position, title: store.name })
      maps.Event.addListener(marker, 'click', () => selectRef.current(store))
      return marker
    })
    const mapRect = container.current?.getBoundingClientRect()
    const panel = container.current?.closest('.app-shell')?.querySelector('.panel')
    const coveredHeight = mapRect && panel
      ? mapRect.bottom - Math.max(mapRect.top, Math.min(panel.getBoundingClientRect().top, mapRect.bottom))
      : 0
    if (visible.length === 1) {
      map.current.setCenter(new maps.LatLng(visible[0].lat!, visible[0].lng!))
      if (coveredHeight) map.current.panBy({ x: 0, y: coveredHeight / 2 })
    }
    else if (visible.length > 1) map.current.fitBounds(bounds, { top: 24, right: 24, bottom: coveredHeight + 24, left: 24 })
    return () => markers.forEach((marker) => marker.setMap(null))
  }, [maps, stores, selected])
  return <div className="map-area"><div className="map-canvas" ref={container} aria-label="음식점 지도" />{(!clientId || failed) && <div className="map-message" role="status">{failed ? '지도를 불러오지 못했습니다.' : '지도를 준비 중입니다.'}</div>}</div>
}
