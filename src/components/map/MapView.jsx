import { useEffect, useMemo, useState } from "react";
import { MapContainer, TileLayer, CircleMarker, Tooltip, ZoomControl, ScaleControl, useMap } from "react-leaflet";
import "leaflet/dist/leaflet.css";
import { CITIES, ISRAEL_CENTER, ISRAEL_ZOOM, ASSET_CATEGORY_LABEL, ASSET_STATUS_LABEL } from "@/lib/israelGeo";
import { SEV_COLOR } from "@/components/command/SeverityBadge";
import { useI18n } from "@/lib/i18n";
import IncidentHoverCard from "@/components/map/IncidentHoverCard";
import MapLegend from "@/components/map/MapLegend";
import { cn } from "@/lib/utils";

const CATEGORY_COLOR = {
  electricity: "hsl(var(--sev-medium))",
  water: "hsl(var(--sev-info))",
  communications: "hsl(262 70% 60%)",
  healthcare: "hsl(330 70% 60%)",
  transportation: "hsl(var(--sev-ok))",
  cybersecurity: "hsl(var(--sev-critical))",
  municipal: "hsl(var(--muted-foreground))",
  emergency: "hsl(var(--sev-high))",
};

function FitIsrael() {
  const map = useMap();
  useEffect(() => {
    map.fitBounds(
      [
        [29.4, 34.2],
        [33.4, 35.7],
      ],
      { padding: [16, 16] }
    );
  }, [map]);
  return null;
}

export default function MapView({ incidents = [], assets = [], resources = [], categories, onSelect, className }) {
  const { t, lang } = useI18n();
  const [layers, setLayers] = useState({ incidents: true, teams: false, infrastructure: true });

  const visibleAssets = useMemo(
    () =>
      assets.filter(
        (a) => a.lat != null && a.lng != null && (!a.category || !categories || categories.includes(a.category))
      ),
    [assets, categories]
  );

  return (
    <div className={cn("relative overflow-hidden rounded-lg border border-border bg-background", className)}>
      <MapContainer
        center={ISRAEL_CENTER}
        zoom={ISRAEL_ZOOM}
        scrollWheelZoom
        zoomControl={false}
        className="h-full w-full"
        style={{ height: "100%", width: "100%", background: "hsl(var(--background))" }}
        worldCopyJump
      >
        <TileLayer
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
          className="nexus-tiles"
          maxZoom={18}
        />
        <ZoomControl position="topright" />
        <ScaleControl position="bottomright" imperial={false} />
        <FitIsrael />

        {CITIES.map((city) => (
          <CircleMarker
            key={city.code}
            center={[city.lat, city.lng]}
            radius={3}
            pathOptions={{ color: "hsl(var(--foreground))", weight: 1, fillColor: "hsl(var(--background))", fillOpacity: 0.9 }}
          >
            <Tooltip permanent direction="top" offset={[0, -4]} opacity={0.9} className="nexus-city">
              {lang === "he" ? city.he : city.en}
            </Tooltip>
          </CircleMarker>
        ))}

        {layers.infrastructure &&
          visibleAssets.map((asset) => {
            const color = CATEGORY_COLOR[asset.category] || "hsl(var(--sev-info))";
            return (
              <CircleMarker
                key={asset.code || asset.id}
                center={[asset.lat, asset.lng]}
                radius={7}
                pathOptions={{ color, weight: 1.5, dashArray: "3 2", fillColor: color, fillOpacity: 0.28 }}
              >
                <Tooltip direction="top" offset={[0, -6]} className="nexus-hover" opacity={1}>
                  <div className="w-[200px] text-start" dir={lang === "he" ? "rtl" : "ltr"}>
                    <div className="text-[11px] font-semibold leading-tight">
                      {lang === "he" && asset.name_he ? asset.name_he : asset.name}
                    </div>
                    <div className="text-[9.5px] text-muted-foreground">
                      {asset.city ? `${asset.city.replace(/_/g, " ")} · ` : ""}
                      {ASSET_CATEGORY_LABEL[asset.category]?.[lang] || asset.category}
                    </div>
                    <div className="mt-0.5 text-[9.5px]">
                      {t("common.status")}: <span className="font-medium">{ASSET_STATUS_LABEL[asset.status]?.[lang] || asset.status}</span>
                    </div>
                    <div className="text-[8.5px] text-muted-foreground">{t("map.simulated_asset")}</div>
                  </div>
                </Tooltip>
              </CircleMarker>
            );
          })}

        {layers.teams &&
          resources.map((resource) => {
            if (resource.lat == null) return null;
            const color =
              resource.status === "available"
                ? "hsl(var(--sev-ok))"
                : resource.status === "unavailable"
                ? "hsl(var(--muted-foreground))"
                : "hsl(var(--sev-medium))";
            return (
              <CircleMarker
                key={resource.id || resource.name}
                center={[resource.lat, resource.lng]}
                radius={9}
                pathOptions={{ color, weight: 1.5, fillOpacity: 0 }}
              >
                <Tooltip direction="top" offset={[0, -6]} className="nexus-hover" opacity={1}>
                  <div className="text-[10.5px]">
                    <div className="font-semibold">{resource.name}</div>
                    <div className="text-[9px] text-muted-foreground">{t(`res.${resource.status}`)}</div>
                  </div>
                </Tooltip>
              </CircleMarker>
            );
          })}

        {layers.incidents &&
          incidents.map((incident) => {
            if (incident.lat == null || incident.lng == null) return null;
            const resolved = incident.status === "resolved";
            const color = resolved ? "hsl(var(--sev-ok))" : SEV_COLOR[incident.severity] || SEV_COLOR.info;
            return (
              <CircleMarker
                key={incident.id || incident.incident_code}
                center={[incident.lat, incident.lng]}
                radius={incident.severity === "critical" && !resolved ? 10 : 8}
                pathOptions={{
                  color: "hsl(var(--background))",
                  weight: 2,
                  fillColor: color,
                  fillOpacity: 0.95,
                  className: incident.severity === "critical" && !resolved ? "nexus-pulse" : undefined,
                }}
                eventHandlers={{ click: () => onSelect?.(incident) }}
              >
                <Tooltip direction="top" offset={[0, -10]} className="nexus-hover" opacity={1}>
                  <IncidentHoverCard incident={incident} assets={assets} lang={lang} />
                </Tooltip>
              </CircleMarker>
            );
          })}
      </MapContainer>

      <div className="absolute end-2 top-2 z-[500] flex flex-col gap-1 rounded border border-border bg-background/95 p-1.5 text-[10px] shadow-lg backdrop-blur">
        {["incidents", "teams", "infrastructure"].map((key) => (
          <label key={key} className="flex cursor-pointer items-center gap-1.5 text-muted-foreground">
            <input
              type="checkbox"
              checked={layers[key]}
              onChange={(e) => setLayers((prev) => ({ ...prev, [key]: e.target.checked }))}
              className="h-3 w-3 accent-[hsl(var(--primary))]"
            />
            {t(`map.${key}`)}
          </label>
        ))}
      </div>

      <MapLegend />

      <div className="pointer-events-none absolute bottom-2 end-2 z-[500] rounded border border-border/70 bg-background/90 px-1.5 py-0.5 text-[9px] uppercase tracking-[0.14em] text-muted-foreground">
        {incidents.filter((i) => i.status !== "resolved").length} {t("map.active_markers")}
      </div>
    </div>
  );
}