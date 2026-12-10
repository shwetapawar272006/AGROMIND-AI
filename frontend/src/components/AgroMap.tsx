import React, { useEffect, useRef } from 'react';
import { LocalizedView } from '../context/LanguageContext';
import L from 'leaflet';

export interface MapMarker {
  lat: number;
  lon: number;
  title: string;
  subtitle?: string;
  color?: string;
}

interface Props {
  center: [number, number];
  zoom?: number;
  markers?: MapMarker[];
  polygonGeoJson?: any;
  onSelectLocation?: (lat: number, lon: number) => void;
  heightClass?: string;
}

export const AgroMap: React.FC<Props> = ({
  center,
  zoom = 11,
  markers = [],
  polygonGeoJson,
  onSelectLocation,
  heightClass = 'h-72',
}) => {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<L.Map | null>(null);
  const layerGroupRef = useRef<L.LayerGroup | null>(null);

  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;
    const map = L.map(containerRef.current).setView(center, zoom);
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; OpenStreetMap contributors',
    }).addTo(map);
    const lg = L.layerGroup().addTo(map);
    mapRef.current = map;
    layerGroupRef.current = lg;

    if (onSelectLocation) {
      map.on('click', (e: L.LeafletMouseEvent) => {
        onSelectLocation(Number(e.latlng.lat.toFixed(5)), Number(e.latlng.lng.toFixed(5)));
      });
    }

    return () => {
      map.remove();
      mapRef.current = null;
    };
  }, []);

  useEffect(() => {
    const map = mapRef.current;
    const lg = layerGroupRef.current;
    if (!map || !lg) return;
    map.setView(center, zoom);
    lg.clearLayers();

    if (polygonGeoJson) {
      try {
        L.geoJSON(polygonGeoJson, {
          style: { color: '#14452F', fillColor: '#4CAF50', fillOpacity: 0.25, weight: 2.5 },
        }).addTo(lg);
      } catch {}
    }

    markers.forEach((m) => {
      const circle = L.circleMarker([m.lat, m.lon], {
        radius: 8,
        color: '#ffffff',
        weight: 2,
        fillColor: m.color || '#14452F',
        fillOpacity: 0.9,
      }).addTo(lg);
      circle.bindPopup(`<strong>${m.title}</strong>${m.subtitle ? `<br/>${m.subtitle}` : ''}`);
    });
  }, [center, zoom, markers, polygonGeoJson]);

  return <LocalizedView>{(<div ref={containerRef} className={`w-full rounded-xl overflow-hidden border border-warm-border ${heightClass}`} />)}</LocalizedView>;
};
