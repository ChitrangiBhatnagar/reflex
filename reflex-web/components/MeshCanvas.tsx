"use client";

import { meshCurve, MESH_LAYOUT, MESH_VIEW, toneCss, toneFromHealth } from "@/lib/meshLayout";
import { labelService } from "@/lib/labels";
import type { SystemGraphResponse } from "@/lib/types";

export function MeshCanvas({
  data,
  active,
  onSelect,
  compact = false,
}: {
  data: SystemGraphResponse | null;
  active?: string | null;
  onSelect?: (id: string) => void;
  compact?: boolean;
}) {
  const nodes = data?.topology.nodes || Object.keys(MESH_LAYOUT).map((id) => ({ id, role: "" }));
  const edges = data?.topology.edges || [];
  const health = data?.health;

  return (
    <svg
      viewBox={`0 0 ${MESH_VIEW.w} ${MESH_VIEW.h}`}
      className={compact ? "h-56 w-full" : "w-full"}
      role="img"
      aria-label="Live mesh: every service linked on the real topology"
    >
      <defs>
        <pattern id="mesh-grid" width="24" height="24" patternUnits="userSpaceOnUse">
          <circle cx="1" cy="1" r="1" fill="currentColor" className="text-muted-foreground" opacity="0.35" />
        </pattern>
        <marker id="mesh-arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto">
          <path d="M 0 1.5 L 10 5 L 0 8.5 z" fill="currentColor" className="text-muted-foreground" />
        </marker>
      </defs>
      <rect width={MESH_VIEW.w} height={MESH_VIEW.h} fill="url(#mesh-grid)" className="text-muted-foreground" />

      {edges.map((e) => {
        const d = meshCurve(e.from, e.to);
        if (!d) return null;
        const related = !active || active === e.from || active === e.to;
        const bad =
          toneFromHealth(e.from, health, edges) === "red" ||
          toneFromHealth(e.to, health, edges) === "red";
        return (
          <g key={`${e.from}-${e.to}`}>
            <path
              d={d}
              fill="none"
              stroke={bad ? "var(--critical)" : "currentColor"}
              className={bad ? "" : "text-muted-foreground"}
              strokeWidth={related ? 2.4 : 1.2}
              strokeOpacity={related ? 0.9 : 0.22}
              markerEnd="url(#mesh-arrow)"
            />
            {related && !bad ? (
              <circle r="3.5" fill="var(--primary)">
                <animateMotion dur="2.8s" repeatCount="indefinite" path={d} />
              </circle>
            ) : null}
          </g>
        );
      })}

      {nodes.map((n) => {
        const box = MESH_LAYOUT[n.id] || { x: 8, y: 8, w: 160, h: 64 };
        const tone = toneFromHealth(n.id, health, edges);
        const color = toneCss(tone);
        const on = active === n.id;
        const role = n.role || (n.id.includes("svc") ? "service" : n.id === "gateway" ? "edge" : "data");
        return (
          <g
            key={n.id}
            className="cursor-pointer"
            onClick={() => onSelect?.(n.id)}
            role="button"
            tabIndex={0}
            onKeyDown={(ev) => {
              if (ev.key === "Enter" || ev.key === " ") onSelect?.(n.id);
            }}
          >
            <rect
              x={box.x}
              y={box.y}
              width={box.w}
              height={box.h}
              rx="14"
              fill="var(--card)"
              stroke={on ? "var(--primary)" : color}
              strokeWidth={on ? 3 : 2}
            />
            <circle cx={box.x + box.w / 2} cy={box.y} r="4" fill={color} />
            <circle cx={box.x + box.w / 2} cy={box.y + box.h} r="4" fill={color} />
            <text
              x={box.x + 16}
              y={box.y + 22}
              fill="currentColor"
              fontSize="10"
              className="fill-muted-foreground"
              style={{ letterSpacing: "0.16em" }}
            >
              {role.toUpperCase()}
            </text>
            <text
              x={box.x + 16}
              y={box.y + 42}
              fill="currentColor"
              fontSize="15"
              fontFamily="var(--font-heading), ui-monospace"
            >
              {labelService(n.id)}
            </text>
            <text x={box.x + 16} y={box.y + 58} fill={color} fontSize="11">
              {tone === "red" ? "Failing" : tone === "amber" ? "Upstream of a failure" : "Healthy"}
            </text>
          </g>
        );
      })}
    </svg>
  );
}
