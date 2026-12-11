import { useEffect, useMemo, useRef } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { MapPin } from "lucide-react";
import { Card } from "@/components/ui/Card";
import type { LoginLocation, SystemUser } from "@/types/api";

export interface MappedUserLocation {
  id: number;
  username: string;
  role: SystemUser["role"];
  department: string;
  loginLocation?: LoginLocation;
}

function markerColor(user: MappedUserLocation): string {
  if (user.loginLocation?.suspicious) return "#ef4444";
  if (user.role === "ADMIN") return "#0284c7";
  if (user.role === "ANALYST") return "#e7b44a";
  return "#19d3a2";
}

function escapeHtml(raw: string): string {
  return raw
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

export function UserLocationsMap({
  users,
  focusedUsername,
}: {
  users: MappedUserLocation[];
  focusedUsername?: string | null;
}) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<L.Map | null>(null);
  const tileLayerRef = useRef<L.TileLayer | null>(null);
  const layerGroupRef = useRef<L.LayerGroup | null>(null);

  const locatedUsers = useMemo(
    () =>
      users.filter(
        (u) =>
          u.loginLocation &&
          Number.isFinite(u.loginLocation.latitude) &&
          Number.isFinite(u.loginLocation.longitude),
      ),
    [users],
  );

  useEffect(() => {
    const el = containerRef.current;
    if (!el || mapRef.current) return;

    try {
      const map = L.map(el, {
        center: [20.5937, 78.9629],
        zoom: 3,
        scrollWheelZoom: true,
      });

      const isLight = document.documentElement.dataset.theme === "light";
      const tileUrl = isLight
        ? "https://{s}.basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}{r}.png"
        : "https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png";

      const tileLayer = L.tileLayer(tileUrl, {
        attribution:
          '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors &copy; <a href="https://carto.com/attributions">CARTO</a>',
        subdomains: "abcd",
        maxZoom: 20,
      }).addTo(map);

      const group = L.layerGroup().addTo(map);
      mapRef.current = map;
      tileLayerRef.current = tileLayer;
      layerGroupRef.current = group;

      const observer = new MutationObserver(() => {
        const nextIsLight = document.documentElement.dataset.theme === "light";
        const nextUrl = nextIsLight
          ? "https://{s}.basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}{r}.png"
          : "https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png";
        tileLayerRef.current?.setUrl(nextUrl);
      });
      observer.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });

      return () => {
        observer.disconnect();
        if (mapRef.current) {
          mapRef.current.remove();
          mapRef.current = null;
          tileLayerRef.current = null;
          layerGroupRef.current = null;
        }
      };
    } catch {
      // jsdom / headless test environments without full layout engine
    }

    return () => {
      if (mapRef.current) {
        mapRef.current.remove();
        mapRef.current = null;
        tileLayerRef.current = null;
        layerGroupRef.current = null;
      }
    };
  }, []);

  useEffect(() => {
    const map = mapRef.current;
    const group = layerGroupRef.current;
    if (!map || !group) return;

    group.clearLayers();
    if (locatedUsers.length === 0) return;

    const bounds: L.LatLngTuple[] = [];

    for (const user of locatedUsers) {
      const loc = user.loginLocation!;
      const pos: L.LatLngTuple = [loc.latitude, loc.longitude];
      bounds.push(pos);

      const color = markerColor(user);
      const circleRadius = Math.max(30, Math.min(2500, loc.accuracy_meters || 100));

      L.circle(pos, {
        radius: circleRadius,
        color,
        fillColor: color,
        fillOpacity: 0.14,
        weight: 1,
      }).addTo(group);

      const marker = L.circleMarker(pos, {
        radius: 8,
        color: "#ffffff",
        weight: 2,
        fillColor: color,
        fillOpacity: 0.95,
      }).addTo(group);

      const suspBadge = loc.suspicious
        ? '<div style="margin-top:4px;color:#ef4444;font-weight:700;">⚠ Suspicious location change</div>'
        : "";
      const popupHtml = `
        <div style="font-family:Inter,sans-serif;font-size:12px;line-height:1.45;min-width:170px;">
          <div style="font-weight:700;">${escapeHtml(user.username)} (${escapeHtml(user.role)})</div>
          <div style="color:#475569;">Dept: ${escapeHtml(user.department)}</div>
          <div style="margin-top:4px;font-family:monospace;font-size:11px;">
            ${loc.latitude.toFixed(5)}, ${loc.longitude.toFixed(5)}
          </div>
          <div style="color:#64748b;font-size:11px;">Accuracy: ±${Math.round(loc.accuracy_meters)}m</div>
          ${suspBadge}
        </div>
      `;
      marker.bindPopup(popupHtml);

      if (focusedUsername && user.username === focusedUsername) {
        map.setView(pos, 13, { animate: true });
        marker.openPopup();
      }
    }

    if (!focusedUsername && bounds.length > 0) {
      if (bounds.length === 1) {
        map.setView(bounds[0], 11);
      } else {
        map.fitBounds(bounds, { padding: [36, 36], maxZoom: 13 });
      }
    }
  }, [locatedUsers, focusedUsername]);

  return (
    <Card className="p-4 sm:p-5">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <MapPin size={17} className="text-[color:var(--color-primary-500)]" />
          <h2 className="text-sm font-semibold text-[color:var(--color-text-primary)]">
            OpenStreetMap Live User Locations ({locatedUsers.length} mapped)
          </h2>
        </div>
        <div className="flex flex-wrap items-center gap-3 text-[11px] text-[color:var(--color-text-muted)]">
          <span className="inline-flex items-center gap-1"><span className="h-2.5 w-2.5 rounded-full bg-[#19d3a2]" /> Employee</span>
          <span className="inline-flex items-center gap-1"><span className="h-2.5 w-2.5 rounded-full bg-[#e7b44a]" /> Analyst</span>
          <span className="inline-flex items-center gap-1"><span className="h-2.5 w-2.5 rounded-full bg-[#0284c7]" /> Admin</span>
          <span className="inline-flex items-center gap-1"><span className="h-2.5 w-2.5 rounded-full bg-[#ef4444]" /> Suspicious</span>
        </div>
      </div>

      <div
        ref={containerRef}
        aria-label="OpenStreetMap user locations"
        className="h-72 w-full overflow-hidden rounded-lg border border-[color:var(--color-border-subtle)] bg-[color:var(--color-surface-1)]"
      />
      {locatedUsers.length === 0 && (
        <p className="mt-2 text-xs text-[color:var(--color-text-muted)]">
          No users have reported browser coordinates yet. Coordinates appear here automatically as users sign in.
        </p>
      )}
    </Card>
  );
}
