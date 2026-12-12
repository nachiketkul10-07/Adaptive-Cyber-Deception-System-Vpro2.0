import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { createPortal } from "react-dom";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { Crosshair, MapPin, Maximize2, Minimize2 } from "lucide-react";
import { Card } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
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

function attachThemeTiles(map: L.Map, isLight: boolean): L.Layer[] {
  if (isLight) {
    const street = L.tileLayer(
      "https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}",
      {
        attribution: "Tiles &copy; Esri &mdash; OpenStreetMap contributors",
        maxZoom: 19,
        keepBuffer: 4,
        updateWhenIdle: false,
        updateWhenZooming: false,
      },
    ).addTo(map);
    return [street];
  }

  const darkBase = L.tileLayer(
    "https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Base/MapServer/tile/{z}/{y}/{x}",
    {
      attribution: "Tiles &copy; Esri &mdash; Dark Gray Canvas",
      maxZoom: 16,
      keepBuffer: 4,
      updateWhenIdle: false,
      updateWhenZooming: false,
    },
  ).addTo(map);

  const darkLabels = L.tileLayer(
    "https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Reference/MapServer/tile/{z}/{y}/{x}",
    {
      maxZoom: 16,
      keepBuffer: 4,
      updateWhenIdle: false,
      updateWhenZooming: false,
    },
  ).addTo(map);

  return [darkBase, darkLabels];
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
  const tileLayersRef = useRef<L.Layer[]>([]);
  const layerGroupRef = useRef<L.LayerGroup | null>(null);
  const hasAutoFittedRef = useRef(false);
  const [isFullscreen, setIsFullscreen] = useState(false);
  const [selectedUsername, setSelectedUsername] = useState<string | null>(focusedUsername ?? null);

  useEffect(() => {
    if (focusedUsername !== undefined) {
      setSelectedUsername(focusedUsername ?? null);
    }
  }, [focusedUsername]);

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

  const unlocatedUsers = useMemo(
    () =>
      users.filter(
        (u) =>
          !u.loginLocation ||
          !Number.isFinite(u.loginLocation.latitude) ||
          !Number.isFinite(u.loginLocation.longitude),
      ),
    [users],
  );

  const fitAllMarkers = useCallback(() => {
    setSelectedUsername(null);
    const map = mapRef.current;
    if (!map || locatedUsers.length === 0) return;
    const bounds: L.LatLngTuple[] = locatedUsers.map((u) => [
      u.loginLocation!.latitude,
      u.loginLocation!.longitude,
    ]);
    if (bounds.length === 1) {
      map.setView(bounds[0], 14, { animate: true });
    } else {
      map.fitBounds(bounds, { padding: [52, 52], maxZoom: 15, animate: true });
    }
  }, [locatedUsers]);

  useEffect(() => {
    if (!isFullscreen) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") setIsFullscreen(false);
    };
    window.addEventListener("keydown", onKeyDown);
    return () => {
      window.removeEventListener("keydown", onKeyDown);
    };
  }, [isFullscreen]);

  // Re-initialize Leaflet cleanly when switching between inline card and full-screen portal
  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;

    hasAutoFittedRef.current = false;

    try {
      const map = L.map(el, {
        center: [20.5937, 78.9629],
        zoom: 4,
        scrollWheelZoom: true,
        zoomSnap: 1,
      });

      tileLayersRef.current = attachThemeTiles(
        map,
        document.documentElement.dataset.theme === "light",
      );

      L.control.scale({ imperial: false }).addTo(map);

      const group = L.layerGroup().addTo(map);
      mapRef.current = map;
      layerGroupRef.current = group;

      const observer = new MutationObserver(() => {
        const currentMap = mapRef.current;
        if (!currentMap) return;
        for (const layer of tileLayersRef.current) {
          currentMap.removeLayer(layer);
        }
        tileLayersRef.current = attachThemeTiles(
          currentMap,
          document.documentElement.dataset.theme === "light",
        );
      });
      observer.observe(document.documentElement, {
        attributes: true,
        attributeFilter: ["data-theme"],
      });

      const timer = window.setTimeout(() => {
        map.invalidateSize();
      }, 40);

      return () => {
        observer.disconnect();
        window.clearTimeout(timer);
        map.remove();
        mapRef.current = null;
        tileLayersRef.current = [];
        layerGroupRef.current = null;
      };
    } catch {
      // jsdom / headless test environments without full layout engine
      return undefined;
    }
  }, [isFullscreen]);

  useEffect(() => {
    const map = mapRef.current;
    const group = layerGroupRef.current;
    if (!map || !group) return;

    group.clearLayers();
    if (locatedUsers.length === 0) return;

    const bounds: L.LatLngTuple[] = [];

    // Group co-located users so markers on the same office/device don't hide each other
    const coordGroups = new Map<string, MappedUserLocation[]>();
    for (const user of locatedUsers) {
      const loc = user.loginLocation!;
      const key = `${loc.latitude.toFixed(4)},${loc.longitude.toFixed(4)}`;
      const list = coordGroups.get(key) ?? [];
      list.push(user);
      coordGroups.set(key, list);
    }

    for (const user of locatedUsers) {
      const loc = user.loginLocation!;
      const key = `${loc.latitude.toFixed(4)},${loc.longitude.toFixed(4)}`;
      const peers = coordGroups.get(key) ?? [user];
      let lat = loc.latitude;
      let lng = loc.longitude;
      if (peers.length > 1) {
        const idx = peers.findIndex((p) => p.username === user.username);
        const angle = (2 * Math.PI * idx) / peers.length;
        const offsetDeg = 0.00028;
        lat += offsetDeg * Math.sin(angle);
        lng += offsetDeg * Math.cos(angle);
      }

      const pos: L.LatLngTuple = [lat, lng];
      bounds.push(pos);

      const color = markerColor(user);
      const circleRadius = Math.max(25, Math.min(2500, loc.accuracy_meters || 80));

      L.circle([loc.latitude, loc.longitude], {
        radius: circleRadius,
        color,
        fillColor: color,
        fillOpacity: 0.14,
        weight: 1.2,
      }).addTo(group);

      const marker = L.circleMarker(pos, {
        radius: 9,
        color: "#ffffff",
        weight: 2.5,
        fillColor: color,
        fillOpacity: 0.98,
      }).addTo(group);

      marker.bindTooltip(`${user.username} (${user.role})`, {
        direction: "top",
        offset: [0, -8],
        permanent: isFullscreen || locatedUsers.length <= 12,
      });

      const suspBadge = loc.suspicious
        ? '<div style="margin-top:4px;color:#ef4444;font-weight:700;">⚠ Suspicious location change</div>'
        : "";
      const capturedText = loc.captured_at
        ? new Date(loc.captured_at).toLocaleString()
        : "Recent login";
      const popupHtml = `
        <div style="font-family:Inter,sans-serif;font-size:12px;line-height:1.45;min-width:190px;">
          <div style="font-weight:700;">${escapeHtml(user.username)} (${escapeHtml(user.role)})</div>
          <div style="color:#475569;">Dept: ${escapeHtml(user.department)}</div>
          <div style="margin-top:4px;font-family:monospace;font-size:11px;">
            ${loc.latitude.toFixed(6)}, ${loc.longitude.toFixed(6)}
          </div>
          <div style="color:#64748b;font-size:11px;">Accuracy: ±${Math.round(loc.accuracy_meters)}m</div>
          <div style="color:#64748b;font-size:11px;">Updated: ${escapeHtml(capturedText)}</div>
          ${suspBadge}
        </div>
      `;
      marker.bindPopup(popupHtml);

      if (selectedUsername && user.username === selectedUsername) {
        map.setView(pos, 15, { animate: true });
        marker.openPopup();
      }
    }

    if (!selectedUsername && !hasAutoFittedRef.current && bounds.length > 0) {
      hasAutoFittedRef.current = true;
      if (bounds.length === 1) {
        map.setView(bounds[0], 14, { animate: false });
      } else {
        map.fitBounds(bounds, { padding: [52, 52], maxZoom: 15, animate: false });
      }
    }
  }, [locatedUsers, selectedUsername, isFullscreen]);

  const mapInner = (
    <>
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <MapPin size={17} className="text-[color:var(--color-primary-500)]" />
          <h2 className="text-sm font-semibold text-[color:var(--color-text-primary)]">
            Live User Locations Map ({locatedUsers.length} mapped)
          </h2>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <div className="hidden sm:flex flex-wrap items-center gap-3 text-[11px] text-[color:var(--color-text-muted)]">
            <span className="inline-flex items-center gap-1"><span className="h-2.5 w-2.5 rounded-full bg-[#19d3a2]" /> Employee</span>
            <span className="inline-flex items-center gap-1"><span className="h-2.5 w-2.5 rounded-full bg-[#e7b44a]" /> Analyst</span>
            <span className="inline-flex items-center gap-1"><span className="h-2.5 w-2.5 rounded-full bg-[#0284c7]" /> Admin</span>
            <span className="inline-flex items-center gap-1"><span className="h-2.5 w-2.5 rounded-full bg-[#ef4444]" /> Suspicious</span>
          </div>

          {locatedUsers.length > 0 && (
            <Button
              size="sm"
              variant="secondary"
              type="button"
              onClick={fitAllMarkers}
              title="Fit all mapped users into view"
            >
              <Crosshair size={14} /> Fit All
            </Button>
          )}
          <Button
            size="sm"
            variant="secondary"
            type="button"
            onClick={() => setIsFullscreen((prev) => !prev)}
            aria-label={isFullscreen ? "Exit full screen map" : "Full screen map"}
          >
            {isFullscreen ? <Minimize2 size={14} /> : <Maximize2 size={14} />}
            {isFullscreen ? "Exit Full Screen" : "Full Screen"}
          </Button>
        </div>
      </div>

      <div
        ref={containerRef}
        aria-label="Live user locations map"
        style={isFullscreen ? { width: "100%", height: "calc(100vh - 148px)" } : undefined}
        className={
          isFullscreen
            ? "w-full overflow-hidden rounded-lg border border-[color:var(--color-border-subtle)] bg-[color:var(--color-surface-1)]"
            : "h-96 w-full overflow-hidden rounded-lg border border-[color:var(--color-border-subtle)] bg-[color:var(--color-surface-1)]"
        }
      />
      {locatedUsers.length > 0 && (
        <div className="mt-2.5 flex flex-wrap items-center gap-1.5 text-[11px]">
          <span className="text-[color:var(--color-text-muted)] mr-1">Focus user:</span>
          {locatedUsers.map((u) => {
            const active = selectedUsername === u.username;
            return (
              <button
                key={u.username}
                type="button"
                onClick={() => setSelectedUsername(u.username)}
                className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 font-mono transition-colors ${
                  active
                    ? "border-[color:var(--color-primary-500)] bg-[color:var(--color-primary-500)]/15 text-[color:var(--color-primary-400)]"
                    : "border-[color:var(--color-border-subtle)] bg-[color:var(--color-surface-1)] text-[color:var(--color-text-secondary)] hover:border-[color:var(--color-border-accent)]"
                }`}
                title={`${u.loginLocation!.latitude.toFixed(4)}, ${u.loginLocation!.longitude.toFixed(4)}`}
              >
                <span className="h-2 w-2 rounded-full" style={{ backgroundColor: markerColor(u) }} />
                <span>{u.username}</span>
              </button>
            );
          })}
          {unlocatedUsers.length > 0 && (
            <span className="ml-2 text-[color:var(--color-text-muted)]">
              Awaiting GPS login: {unlocatedUsers.map((u) => u.username).join(", ")}
            </span>
          )}
        </div>
      )}
      {locatedUsers.length === 0 && (
        <p className="mt-2 text-xs text-[color:var(--color-text-muted)]">
          No users have reported browser coordinates yet. Coordinates appear here automatically as users sign in.
        </p>
      )}
    </>
  );

  if (isFullscreen && typeof document !== "undefined") {
    return createPortal(
      <div
        role="dialog"
        aria-modal="true"
        aria-label="Full screen user locations map"
        style={{ position: "fixed", inset: 0, zIndex: 9999, width: "100vw", height: "100vh" }}
        className="flex flex-col bg-[color:var(--color-bg-base)] p-4 sm:p-5"
      >
        {mapInner}
      </div>,
      document.body,
    );
  }

  return <Card className="p-4 sm:p-5">{mapInner}</Card>;
}
