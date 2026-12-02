"use client";

import { useRouter } from "next/navigation";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { forceCenter, forceCollide, forceLink, forceManyBody, forceSimulation, forceX, forceY, type SimulationNodeDatum } from "d3-force";

export type GNode = {
  id: string;
  label: string;
  kind: "self" | "ward" | "org" | "doc" | "event" | "email";
  status?: "overdue" | "soon" | "open" | "done" | "action";
  sub?: string;
  href?: string;
  weight?: number;
};
export type GLink = { source: string; target: string };

type SimNode = GNode & SimulationNodeDatum & { degree: number };

const COLOR = {
  fg: "var(--color-fg)",
  muted: "var(--color-muted)",
  faint: "var(--color-faint)",
  line: "var(--color-line)",
  lineStrong: "var(--color-line-strong)",
  accent: "var(--color-accent)",
  danger: "var(--color-danger)",
  ok: "var(--color-ok)",
  bg: "var(--color-bg)",
};

function radius(n: SimNode) {
  if (n.kind === "self") return 8;
  if (n.kind === "ward") return 4.5 + Math.min(4, Math.sqrt(n.degree) * 0.9);
  if (n.kind === "org") return 2.5 + Math.min(5, Math.sqrt(n.degree) * 1.1);
  if (n.kind === "event") return 3.2;
  return 2.8;
}

function fill(n: SimNode) {
  if (n.kind === "event") return n.status === "overdue" ? COLOR.danger : n.status === "soon" ? COLOR.accent : n.status === "done" ? COLOR.ok : COLOR.muted;
  if (n.kind === "self") return COLOR.fg;
  if (n.kind === "ward") return COLOR.fg;
  if (n.kind === "org") return COLOR.bg;
  if (n.kind === "doc") return n.status === "action" ? COLOR.accent : COLOR.faint;
  return COLOR.faint;
}

/** Force-directed map of people, authorities, letters and dates. Hover to see neighbours, scroll to zoom, drag to move. */
export default function Graph({ nodes, links, height = 560, legend = true }: { nodes: GNode[]; links: GLink[]; height?: number; legend?: boolean }) {
  const router = useRouter();
  const box = useRef<HTMLDivElement>(null);
  const [size, setSize] = useState({ w: 900, h: height });
  const [tick, setTick] = useState(0);
  const [view, setView] = useState({ x: 0, y: 0, k: 1 });
  const [hover, setHover] = useState<string | null>(null);
  const touched = useRef(false);
  const drag = useRef<{ mode: "pan" | "node"; id?: string; sx: number; sy: number; vx: number; vy: number; moved: boolean } | null>(null);

  const { sim, simNodes, simLinks, neighbours } = useMemo(() => {
    const degree: Record<string, number> = {};
    links.forEach((l) => {
      degree[l.source] = (degree[l.source] ?? 0) + 1;
      degree[l.target] = (degree[l.target] ?? 0) + 1;
    });
    const simNodes: SimNode[] = nodes.map((n) => ({ ...n, degree: degree[n.id] ?? 0 }));
    const byId = new Map(simNodes.map((n) => [n.id, n]));
    const simLinks = links.filter((l) => byId.has(l.source) && byId.has(l.target)).map((l) => ({ source: l.source, target: l.target }));
    const neighbours = new Map<string, Set<string>>();
    simLinks.forEach((l) => {
      if (!neighbours.has(l.source)) neighbours.set(l.source, new Set());
      if (!neighbours.has(l.target)) neighbours.set(l.target, new Set());
      neighbours.get(l.source)!.add(l.target);
      neighbours.get(l.target)!.add(l.source);
    });
    const sim = forceSimulation(simNodes)
      .force(
        "link",
        forceLink<SimNode, { source: string | SimNode; target: string | SimNode }>(simLinks)
          .id((d) => d.id)
          .distance((l) => {
            const s = l.source as SimNode, t = l.target as SimNode;
            if (s.kind === "self" || t.kind === "self") return 90;
            if (s.kind === "org" || t.kind === "org") return s.kind === "ward" || t.kind === "ward" ? 85 : 40;
            if (s.kind === "doc" && t.kind === "event") return 18;
            if (t.kind === "event" || s.kind === "event") return 26;
            if (t.kind === "doc" || s.kind === "doc") return 34;
            return 60;
          })
          .strength(0.7),
      )
      .force("charge", forceManyBody<SimNode>().strength((n) => (n.kind === "ward" || n.kind === "self" ? -420 : n.kind === "org" ? -140 : -50)))
      .force("collide", forceCollide<SimNode>().radius((n) => radius(n) + (n.kind === "ward" || n.kind === "self" ? 16 : 4)))
      .force("x", forceX(0).strength(0.04))
      .force("y", forceY(0).strength(0.06))
      .force("center", forceCenter(0, 0))
      .stop();
    for (let i = 0; i < 320; i++) sim.tick();
    return { sim, simNodes, simLinks: simLinks as unknown as { source: SimNode; target: SimNode }[], neighbours };
  }, [nodes, links]);

  const fit = useCallback(() => {
    const el = box.current;
    if (!el) return;
    const w = el.clientWidth, h = el.clientHeight;
    const xs = simNodes.map((n) => n.x ?? 0), ys = simNodes.map((n) => n.y ?? 0);
    const minX = Math.min(...xs), maxX = Math.max(...xs), minY = Math.min(...ys), maxY = Math.max(...ys);
    const k = Math.min(2.2, Math.max(0.35, Math.min((w - 80) / Math.max(1, maxX - minX), (h - 80) / Math.max(1, maxY - minY))));
    setView({ k, x: w / 2 - ((minX + maxX) / 2) * k, y: h / 2 - ((minY + maxY) / 2) * k });
  }, [simNodes]);

  // Fit the finished layout into the frame.
  useEffect(() => {
    const el = box.current;
    if (!el) return;
    // Re-fit whenever the frame changes size, until the user pans or zooms themselves.
    const ro = new ResizeObserver(() => {
      setSize({ w: el.clientWidth, h: el.clientHeight });
      if (!touched.current) fit();
    });
    ro.observe(el);
    setSize({ w: el.clientWidth, h: el.clientHeight });
    fit();
    return () => ro.disconnect();
  }, [fit]);

  // Zoom with pinch or ⌘/ctrl + wheel; a plain wheel keeps scrolling the page.
  useEffect(() => {
    const el = box.current;
    if (!el) return;
    const onWheel = (e: WheelEvent) => {
      if (!e.ctrlKey && !e.metaKey) return;
      e.preventDefault();
      touched.current = true;
      const r = el.getBoundingClientRect();
      const px = e.clientX - r.left, py = e.clientY - r.top;
      setView((v) => {
        const k = Math.min(5, Math.max(0.25, v.k * Math.exp(-e.deltaY * 0.01)));
        return { k, x: px - ((px - v.x) / v.k) * k, y: py - ((py - v.y) / v.k) * k };
      });
    };
    el.addEventListener("wheel", onWheel, { passive: false });
    return () => el.removeEventListener("wheel", onWheel);
  }, []);

  const zoomBy = (f: number) => {
    touched.current = true;
    setView((v) => {
      const cx = size.w / 2, cy = size.h / 2;
      const k = Math.min(5, Math.max(0.25, v.k * f));
      return { k, x: cx - ((cx - v.x) / v.k) * k, y: cy - ((cy - v.y) / v.k) * k };
    });
  };

  useEffect(() => {
    sim.on("tick", () => setTick((t) => t + 1));
    return () => {
      sim.stop();
      sim.on("tick", null);
    };
  }, [sim]);

  const toWorld = (cx: number, cy: number) => {
    const r = box.current!.getBoundingClientRect();
    return { x: (cx - r.left - view.x) / view.k, y: (cy - r.top - view.y) / view.k };
  };

  const onPointerDown = (e: React.PointerEvent, id?: string) => {
    e.stopPropagation();
    (e.target as Element).setPointerCapture?.(e.pointerId);
    drag.current = { mode: id ? "node" : "pan", id, sx: e.clientX, sy: e.clientY, vx: view.x, vy: view.y, moved: false };
    if (id) sim.alphaTarget(0.25).restart();
  };
  const onPointerMove = (e: React.PointerEvent) => {
    const d = drag.current;
    if (!d) return;
    if (Math.abs(e.clientX - d.sx) + Math.abs(e.clientY - d.sy) > 3) d.moved = touched.current = true;
    if (d.mode === "pan") setView((v) => ({ ...v, x: d.vx + e.clientX - d.sx, y: d.vy + e.clientY - d.sy }));
    else {
      const n = simNodes.find((n) => n.id === d.id)!;
      const p = toWorld(e.clientX, e.clientY);
      n.fx = p.x;
      n.fy = p.y;
    }
  };
  const onPointerUp = () => {
    const d = drag.current;
    drag.current = null;
    if (d?.mode === "node") {
      sim.alphaTarget(0);
      const n = simNodes.find((n) => n.id === d.id)!;
      n.fx = null;
      n.fy = null;
      if (!d.moved && n.href) router.push(n.href);
    }
  };

  const focus = hover ? new Set([hover, ...(neighbours.get(hover) ?? [])]) : null;
  const hovered = hover ? simNodes.find((n) => n.id === hover) : null;
  const showLabel = (n: SimNode) =>
    focus
      ? focus.has(n.id)
      : n.kind === "self" || n.kind === "ward" || n.kind === "org" || view.k > 2.2;
  void tick;

  return (
    <div
      ref={box}
      className="relative w-full select-none touch-none overflow-hidden"
      style={{ height }}
      onPointerDown={(e) => onPointerDown(e)}
      onPointerMove={onPointerMove}
      onPointerUp={onPointerUp}
      onPointerLeave={onPointerUp}
    >
      <svg width={size.w} height={size.h} className="block cursor-grab active:cursor-grabbing" role="img" aria-label="Map of people, authorities, letters and dates">
        <g transform={`translate(${view.x},${view.y}) scale(${view.k})`}>
          {simLinks.map((l, i) => {
            const on = focus && focus.has(l.source.id) && focus.has(l.target.id) && (l.source.id === hover || l.target.id === hover);
            return (
              <line
                key={i}
                x1={l.source.x}
                y1={l.source.y}
                x2={l.target.x}
                y2={l.target.y}
                stroke={on ? COLOR.fg : COLOR.lineStrong}
                strokeOpacity={focus && !on ? 0.25 : on ? 0.9 : 0.75}
                strokeWidth={(on ? 1.3 : 0.8) / Math.sqrt(view.k)}
              />
            );
          })}
          {simNodes.map((n) => {
            const r = radius(n);
            const dim = focus && !focus.has(n.id);
            return (
              <g
                key={n.id}
                transform={`translate(${n.x},${n.y})`}
                opacity={dim ? 0.18 : 1}
                style={{ transition: "opacity 160ms var(--ease-out-quint)", cursor: n.href ? "pointer" : "grab" }}
                onPointerDown={(e) => onPointerDown(e, n.id)}
                onPointerEnter={() => setHover(n.id)}
                onPointerLeave={() => setHover((h) => (h === n.id ? null : h))}
              >
                <circle r={r + 6} fill="transparent" />
                {n.kind === "doc" ? (
                  <rect x={-r} y={-r * 1.25} width={r * 2} height={r * 2.5} rx={0.6} fill={COLOR.bg} stroke={fill(n)} strokeWidth={1.1} />
                ) : n.kind === "event" ? (
                  <path d={`M0 ${-r * 1.25} L${r * 1.25} 0 L0 ${r * 1.25} L${-r * 1.25} 0Z`} fill={fill(n)} />
                ) : (
                  <circle
                    r={r}
                    fill={fill(n)}
                    stroke={n.kind === "org" ? (n.degree > 1 ? COLOR.muted : COLOR.faint) : n.kind === "ward" && n.status === "overdue" ? COLOR.danger : "none"}
                    strokeWidth={n.kind === "ward" ? 1.6 : 1.1}
                  />
                )}
                {n.kind === "ward" && n.status === "overdue" && <circle r={1.6} fill={COLOR.danger} />}
                {showLabel(n) && (
                  <text
                    y={r + 11 / Math.sqrt(view.k)}
                    textAnchor="middle"
                    fontSize={(n.kind === "ward" || n.kind === "self" ? 11 : 9.5) / Math.sqrt(view.k)}
                    fill={n.kind === "ward" || n.kind === "self" || n.id === hover ? COLOR.fg : COLOR.muted}
                    style={{ paintOrder: "stroke", stroke: COLOR.bg, strokeWidth: 3 / Math.sqrt(view.k), pointerEvents: "none" }}
                  >
                    {n.label.length > 34 ? `${n.label.slice(0, 32)}…` : n.label}
                  </text>
                )}
              </g>
            );
          })}
        </g>
      </svg>

      {hovered && (
        <div className="pointer-events-none absolute left-3 top-3 max-w-sm rounded-lg border border-line bg-panel/95 px-3 py-2 shadow-[0_8px_24px_rgb(0_0_0/0.4)]">
          <p className="text-[13px] text-fg">{hovered.label}</p>
          {hovered.sub && <p className="mt-0.5 font-mono text-[11px] text-muted">{hovered.sub}</p>}
          <p className="mt-0.5 font-mono text-[11px] text-faint">{(neighbours.get(hovered.id)?.size ?? 0)} connections{hovered.href ? " · click to open" : ""}</p>
        </div>
      )}
      {legend && (
        <div className="pointer-events-none absolute right-4 bottom-3 flex flex-wrap justify-end gap-x-4 gap-y-1 text-[12px] text-muted">
          <LegendItem shape="circle" color={COLOR.fg} label="person" />
          <LegendItem shape="ring" color={COLOR.muted} label="authority / sender" />
          <LegendItem shape="rect" color={COLOR.faint} label="letter" />
          <LegendItem shape="diamond" color={COLOR.danger} label="overdue" />
          <LegendItem shape="diamond" color={COLOR.accent} label="due ≤ 14 days" />
          <LegendItem shape="diamond" color={COLOR.muted} label="later" />
          <LegendItem shape="diamond" color={COLOR.ok} label="done" />
        </div>
      )}
      <div className="absolute right-3 top-3 flex items-center gap-1" onPointerDown={(e) => e.stopPropagation()}>
        <span className="mr-2 text-[11px] text-faint hidden sm:inline">drag to move · pinch or ⌘ + scroll to zoom</span>
        <ZoomButton title="Zoom in" onClick={() => zoomBy(1.3)}>+</ZoomButton>
        <ZoomButton title="Zoom out" onClick={() => zoomBy(1 / 1.3)}>−</ZoomButton>
        <ZoomButton
          title="Fit to frame"
          onClick={() => {
            touched.current = false;
            fit();
          }}
        >
          ⤢
        </ZoomButton>
      </div>
    </div>
  );
}

function LegendItem({ shape, color, label }: { shape: "circle" | "ring" | "rect" | "diamond"; color: string; label: string }) {
  return (
    <span className="inline-flex items-center gap-1.5">
      <svg viewBox="0 0 10 10" className="size-2.5" aria-hidden>
        {shape === "circle" && <circle cx="5" cy="5" r="4" fill={color} />}
        {shape === "ring" && <circle cx="5" cy="5" r="3.5" fill="none" stroke={color} strokeWidth="1.3" />}
        {shape === "rect" && <rect x="2" y="1" width="6" height="8" rx="0.8" fill="none" stroke={color} strokeWidth="1.2" />}
        {shape === "diamond" && <path d="M5 0.5 9.5 5 5 9.5 0.5 5Z" fill={color} />}
      </svg>
      {label}
    </span>
  );
}

function ZoomButton({ title, onClick, children }: { title: string; onClick: () => void; children: React.ReactNode }) {
  return (
    <button
      type="button"
      onClick={onClick}
      title={title}
      aria-label={title}
      className="size-7 grid place-items-center rounded-md bg-panel border border-line text-muted hover:text-fg hover:border-line-strong text-[14px] cursor-pointer"
    >
      {children}
    </button>
  );
}
