import { Suspense, lazy } from "react";
import { ClientOnly } from "@tanstack/react-router";
import { cn } from "@/lib/utils";

const MapView = lazy(() => import("@/components/map/MapView"));

function MapSkeleton({ className }) {
  return (
    <div className={cn("flex items-center justify-center rounded-lg border border-border bg-background grid-bg", className)}>
      <span className="text-[11px] text-muted-foreground">…</span>
    </div>
  );
}

/**
 * The map library touches `window` on import, so it is loaded lazily and only
 * in the browser. The page itself stays server-rendered.
 */
export default function OperationalMap(props) {
  return (
    <ClientOnly fallback={<MapSkeleton className={props.className} />}>
      <Suspense fallback={<MapSkeleton className={props.className} />}>
        <MapView {...props} />
      </Suspense>
    </ClientOnly>
  );
}