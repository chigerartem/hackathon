"use client";

import { useRouter } from "next/navigation";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  forceCollide,
  forceLink,
  forceManyBody,
  forceSimulation,
  forceX,
  forceY,
  type Simulation,
  type SimulationLinkDatum,
  type SimulationNodeDatum,
} from "d3-force";

export type GNode = {
  id: string;
  label: string;
  kind: "self" | "ward" | "org" | "doc" | "event" | "email" | "family" | "pro";
  status?: "overdue" | "soon" | "open" | "done" | "action";
  sub?: string;
  href?: string;
};
export type GLink = { source: string; target: string };

type N = GNode & SimulationNodeDatum & { degree: number };
type L = SimulationLinkDatum<N> & { source: N; target: N };

/** Node colours: muted groups like an Obsidian graph, real colour only for date status. */
const PALETTE = {
  ward: "#f4f4f4",
  family: "#8fb4ff",
  pro: "#6fd0c4",
  org: "#b9a6ff",
  doc: "#8a8a8a",
  email: "#8a8a8a",
  overdue: "#f07a6e",
  soon: "#f0bf5c",
  done: "#6fcf8a",
  open: "#b8b8b8",
};

function color(n: GNode) {
  if (n.kind === "event") return PALETTE[n.status === "overdue" || n.status === "soon" || n.status === "done" ? n.status : "open"];
  if (n.kind === "self" || n.kind === "ward") return PALETTE.ward;
  if (n.kind === "doc" && n.status === "action") return PALETTE.soon;
  return PALETTE[n.kind as keyof typeof PALETTE] ?? PALETTE.doc;
}

function radius(n: N) {
  if (n.kind === "self" || n.kind === "ward") return 11;
  if (n.kind === "org") return 5 + Math.min(5, Math.sqrt(n.degree) * 1.3);
  if (n.kind === "family" || n.kind === "pro") return 5.5;
  if (n.kind === "event") return 4;
  return 3.6;
}

const LEGEND: [string, string][] = [
  [PALETTE.ward, "person"],
  [PALETTE.family, "family"],
  [PALETTE.pro, "doctors & services"],
  [PALETTE.org, "authorities & senders"],
  [PALETTE.doc, "letters"],
  [PALETTE.overdue, "overdue"],
  [PALETTE.soon, "due soon / to do"],
  [PALETTE.done, "done"],
];

/**
 * Interactive force graph in the spirit of Obsidian: the layout settles live, nodes can be pulled around
 * and drag their neighbours along, hovering lights up a node's links. Click a node to open it.
 */
export default function Graph({
  nodes,
  links,
  height = 560,
  fill = false,
  legend = true,
  wheelZoom = false,
}: {
  nodes: GNode[];
  links: GLink[];
  height?: number;
  /** Grow to the parent's height (at least `height`), e.g. inside a dashboard card. */
  fill?: boolean;
  legend?: boolean;
  /** Plain wheel zooms (dedicated graph view). Otherwise only pinch / ⌘ + wheel, so the page still scrolls. */
  wheelZoom?: boolean;
}) {
  const router = useRouter();
  const box = useRef<HTMLDivElement>(null);
  const [size, setSize] = useState({ w: 800, h: height });
  const [, setFrame] = useState(0);
  const [view, setView] = useState({ x: 400, y: height / 2, k: 1 });
  const [hover, setHover] = useState<string | null>(null);
  const touched = useRef(false);
  const drag = useRef<{ mode: "pan" | "node"; node?: N; sx: number; sy: number; vx: number; vy: number; moved: boolean } | null>(null);

  const { sim, simNodes, simLinks, neighbours } = useMemo(() => {
    const degree: Record<string, number> = {};
    links.forEach((l) => {
      degree[l.source] = (degree[l.source] ?? 0) + 1;
      degree[l.target] = (degree[l.target] ?? 0) + 1;
    });
    // Start everyone close to the centre so the graph unfolds on load.
    const simNodes: N[] = nodes.map((n, i) => {
      const a = i * 2.399963;
      const r = n.kind === "ward" || n.kind === "self" ? 0 : 12 + Math.sqrt(i) * 6;
      return { ...n, degree: degree[n.id] ?? 0, x: Math.cos(a) * r, y: Math.sin(a) * r };
    });
    const byId = new Map(simNodes.map((n) => [n.id, n]));
    const raw = links.filter((l) => byId.has(l.source) && byId.has(l.target));
    const neighbours = new Map<string, Set<string>>();
    raw.forEach((l) => {
      if (!neighbours.has(l.source)) neighbours.set(l.source, new Set());
      if (!neighbours.has(l.target)) neighbours.set(l.target, new Set());
      neighbours.get(l.source)!.add(l.target);
      neighbours.get(l.target)!.add(l.source);
    });
    const simLinks = raw.map((l) => ({ source: l.source, target: l.target })) as unknown as L[];
    const sim: Simulation<N, L> = forceSimulation(simNodes)
      .force(
        "link",
        forceLink<N, L>(simLinks)
          .id((d) => d.id)
          .distance((l) => {
            const k = [l.source.kind, l.target.kind];
            if (k.includes("event")) return 42;
            if (k.includes("doc") || k.includes("email")) return k.includes("org") ? 62 : 120;
            if (k.includes("family") || k.includes("pro")) return 150;
            if (k.includes("org")) return 175;
            return 110;
          })
          .strength(0.6),
      )
      .force("charge", forceManyBody<N>().strength((n) => (n.kind === "ward" || n.kind === "self" ? -900 : n.kind === "org" ? -380 : n.kind === "family" || n.kind === "pro" ? -260 : -120)).distanceMax(600))
      .force("collide", forceCollide<N>().radius((n) => radius(n) + (n.kind === "doc" || n.kind === "event" || n.kind === "email" ? 8 : 22)).strength(0.9))
      .force("x", forceX<N>(0).strength(0.035))
      .force("y", forceY<N>(0).strength(0.045))
      .alpha(1)
      .alphaDecay(0.028)
      .velocityDecay(0.32)
      .stop();
    return { sim, simNodes, simLinks, neighbours };
  }, [nodes, links]);

  const fitView = useCallback(
    (w: number, h: number) => {
      const xs = simNodes.map((n) => n.x ?? 0), ys = simNodes.map((n) => n.y ?? 0);
      const minX = Math.min(...xs), maxX = Math.max(...xs), minY = Math.min(...ys), maxY = Math.max(...ys);
      const k = Math.min(1.8, Math.max(0.3, Math.min((w - 110) / Math.max(1, maxX - minX), (h - 110) / Math.max(1, maxY - minY))));
      return { k, x: w / 2 - ((minX + maxX) / 2) * k, y: h / 2 - ((minY + maxY) / 2) * k };
    },
    [simNodes],
  );

  // Live simulation, drawn once per animation frame. Until the user takes over, the camera eases to fit.
  useEffect(() => {
    let raf = 0;
    let running = true;
    const loop = () => {
      if (!running) return;
      if (sim.alpha() > sim.alphaMin()) {
        sim.tick();
        const el = box.current;
        if (el && !touched.current) {
          const target = fitView(el.clientWidth, el.clientHeight);
          setView((v) => ({ k: v.k + (target.k - v.k) * 0.12, x: v.x + (target.x - v.x) * 0.12, y: v.y + (target.y - v.y) * 0.12 }));
        }
        setFrame((f) => f + 1);
      }
      raf = requestAnimationFrame(loop);
    };
    const el = box.current;
    if (el) setView(fitView(el.clientWidth, el.clientHeight));
    raf = requestAnimationFrame(loop);
    return () => {
      running = false;
      cancelAnimationFrame(raf);
    };
  }, [sim, fitView]);

  useEffect(() => {
    const el = box.current;
    if (!el) return;
    const ro = new ResizeObserver(() => {
      setSize({ w: el.clientWidth, h: el.clientHeight });
      if (!touched.current) setView(fitView(el.clientWidth, el.clientHeight));
    });
    ro.observe(el);
    setSize({ w: el.clientWidth, h: el.clientHeight });
    return () => ro.disconnect();
  }, [fitView]);

  // Zoom towards the pointer. Native listener so we can stop the page from scrolling.
  useEffect(() => {
    const el = box.current;
    if (!el) return;
    const onWheel = (e: WheelEvent) => {
      if (!wheelZoom && !e.ctrlKey && !e.metaKey) return;
      e.preventDefault();
      touched.current = true;
      const r = el.getBoundingClientRect();
      const px = e.clientX - r.left, py = e.clientY - r.top;
      const f = Math.exp(-e.deltaY * (e.ctrlKey ? 0.01 : 0.0018));
      setView((v) => {
        const k = Math.min(4, Math.max(0.2, v.k * f));
        return { k, x: px - ((px - v.x) / v.k) * k, y: py - ((py - v.y) / v.k) * k };
      });
    };
    el.addEventListener("wheel", onWheel, { passive: false });
    return () => el.removeEventListener("wheel", onWheel);
  }, [wheelZoom]);

  const zoomBy = (f: number) => {
    touched.current = true;
    setView((v) => {
      const cx = size.w / 2, cy = size.h / 2;
      const k = Math.min(4, Math.max(0.2, v.k * f));
      return { k, x: cx - ((cx - v.x) / v.k) * k, y: cy - ((cy - v.y) / v.k) * k };
    });
  };
  const refit = () => {
    touched.current = false;
    setView(fitView(size.w, size.h));
    sim.alpha(0.5);
  };

  const toWorld = (cx: number, cy: number) => {
    const r = box.current!.getBoundingClientRect();
    return { x: (cx - r.left - view.x) / view.k, y: (cy - r.top - view.y) / view.k };
  };

  const onPointerDown = (e: React.PointerEvent, node?: N) => {
    e.stopPropagation();
    box.current?.setPointerCapture(e.pointerId);
    drag.current = { mode: node ? "node" : "pan", node, sx: e.clientX, sy: e.clientY, vx: view.x, vy: view.y, moved: false };
    if (node) {
      node.fx = node.x;
      node.fy = node.y;
    }
  };
  const onPointerMove = (e: React.PointerEvent) => {
    const d = drag.current;
    if (!d) return;
    if (!d.moved && Math.abs(e.clientX - d.sx) + Math.abs(e.clientY - d.sy) > 3) {
      d.moved = true;
      if (d.mode === "node") sim.alphaTarget(0.35).alpha(Math.max(sim.alpha(), 0.35));
      else touched.current = true;
    }
    if (!d.moved) return;
    if (d.mode === "pan") setView((v) => ({ ...v, x: d.vx + e.clientX - d.sx, y: d.vy + e.clientY - d.sy }));
    else if (d.node) {
      const p = toWorld(e.clientX, e.clientY);
      d.node.fx = p.x;
      d.node.fy = p.y;
      touched.current = true;
    }
  };
  const onPointerUp = () => {
    const d = drag.current;
    drag.current = null;
    if (d?.mode === "node" && d.node) {
      sim.alphaTarget(0);
      d.node.fx = null;
      d.node.fy = null;
      if (!d.moved && d.node.href) router.push(d.node.href);
    }
  };

  const focus = hover ? new Set([hover, ...(neighbours.get(hover) ?? [])]) : null;
  const hovered = hover ? simNodes.find((n) => n.id === hover) : null;
  const s = 1 / Math.sqrt(view.k);
  const labelFor = (n: N) => {
    if (focus) return focus.has(n.id);
    if (n.kind === "ward" || n.kind === "self" || n.kind === "org" || n.kind === "family" || n.kind === "pro") return true;
    return view.k > 1.35;
  };

  return (
    <div
      ref={box}
      className={`relative w-full select-none touch-none overflow-hidden ${fill ? "flex-1" : ""}`}
      style={{ ...(fill ? { minHeight: height } : { height }), background: "radial-gradient(ellipse at center, #1c1c1c 0%, #121212 70%)" }}
      onPointerDown={(e) => onPointerDown(e)}
      onPointerMove={onPointerMove}
      onPointerUp={onPointerUp}
      onPointerCancel={onPointerUp}
    >
      <svg width={size.w} height={size.h} className="block cursor-grab active:cursor-grabbing" role="img" aria-label="Graph of people, authorities, letters and dates">
        <defs>
          <filter id="glow" x="-200%" y="-200%" width="500%" height="500%">
            <feGaussianBlur stdDeviation="5" result="b" />
            <feMerge>
              <feMergeNode in="b" />
              <feMergeNode in="SourceGraphic" />
            </feMerge>
          </filter>
        </defs>
        <g transform={`translate(${view.x},${view.y}) scale(${view.k})`}>
          {simLinks.map((l, i) => {
            const on = hover !== null && (l.source.id === hover || l.target.id === hover);
            return (
              <line
                key={i}
                x1={l.source.x}
                y1={l.source.y}
                x2={l.target.x}
                y2={l.target.y}
                stroke={on ? "#d9d0ff" : "#ffffff"}
                strokeOpacity={on ? 0.75 : focus ? 0.04 : 0.13}
                strokeWidth={(on ? 1.6 : 1) * s}
                style={{ transition: "stroke-opacity 180ms" }}
              />
            );
          })}
          {simNodes.map((n) => {
            const r = radius(n);
            const dim = focus && !focus.has(n.id);
            const big = n.kind === "ward" || n.kind === "self";
            const isHover = n.id === hover;
            return (
              <g
                key={n.id}
                transform={`translate(${n.x},${n.y})`}
                opacity={dim ? 0.14 : 1}
                style={{ transition: "opacity 180ms var(--ease-out-quint)", cursor: n.href ? "pointer" : "grab" }}
                onPointerDown={(e) => onPointerDown(e, n)}
                onPointerEnter={() => setHover(n.id)}
                onPointerLeave={() => setHover((h) => (h === n.id ? null : h))}
              >
                <circle r={r + 8} fill="transparent" />
                {(big || isHover) && <circle r={r + (isHover ? 5 : 3)} fill={color(n)} opacity={0.18} filter="url(#glow)" />}
                <circle
                  r={isHover ? r * 1.25 : r}
                  fill={color(n)}
                  stroke={big && n.status === "overdue" ? PALETTE.overdue : isHover ? "#ffffff" : "none"}
                  strokeWidth={big ? 2.2 : 1.2}
                  style={{ transition: "r 160ms var(--ease-out-quint)" }}
                />
                {labelFor(n) && (
                  <text
                    y={r + 13 * s}
                    textAnchor="middle"
                    fontSize={(big ? 13 : 11) * s}
                    fontWeight={big ? 600 : 400}
                    fill={big || isHover ? "#f4f4f4" : "#b8b8b8"}
                    style={{ paintOrder: "stroke", stroke: "#141414", strokeWidth: 3.5 * s, strokeLinejoin: "round", pointerEvents: "none" }}
                  >
                    {n.label.length > 30 && !isHover ? `${n.label.slice(0, 28)}…` : n.label}
                  </text>
                )}
              </g>
            );
          })}
        </g>
      </svg>

      {hovered && (
        <div className="pointer-events-none absolute left-3 top-3 max-w-xs rounded-xl border border-line bg-panel/95 backdrop-blur px-3.5 py-2.5 shadow-[0_8px_24px_rgb(0_0_0/0.45)]">
          <p className="text-[13px] text-fg">{hovered.label}</p>
          {hovered.sub && <p className="mt-0.5 text-[12px] text-muted">{hovered.sub}</p>}
          <p className="mt-1 text-[11px] text-faint">
            {neighbours.get(hovered.id)?.size ?? 0} connections{hovered.href ? " · click to open" : " · drag to move"}
          </p>
        </div>
      )}

      <div className="absolute right-3 top-3 flex items-center gap-1" onPointerDown={(e) => e.stopPropagation()}>
        <span className="mr-2 text-[11px] text-faint hidden md:inline">{wheelZoom ? "scroll to zoom" : "pinch or ⌘ + scroll to zoom"} · drag nodes</span>
        <ZoomButton title="Zoom in" onClick={() => zoomBy(1.3)}>
          +
        </ZoomButton>
        <ZoomButton title="Zoom out" onClick={() => zoomBy(1 / 1.3)}>
          −
        </ZoomButton>
        <ZoomButton title="Fit to frame" onClick={refit}>
          ⤢
        </ZoomButton>
      </div>

      {legend && (
        <div className="pointer-events-none absolute left-3 bottom-3 right-3 flex flex-wrap gap-x-3.5 gap-y-1 text-[11px] text-muted">
          {LEGEND.map(([c, label]) => (
            <span key={label} className="inline-flex items-center gap-1.5">
              <span className="size-2 rounded-full" style={{ background: c }} />
              {label}
            </span>
          ))}
        </div>
      )}
    </div>
  );
}

function ZoomButton({ title, onClick, children }: { title: string; onClick: () => void; children: React.ReactNode }) {
  return (
    <button
      type="button"
      onClick={onClick}
      title={title}
      aria-label={title}
      className="size-7 grid place-items-center rounded-md bg-panel/90 border border-line text-muted hover:text-fg hover:border-line-strong text-[14px] cursor-pointer"
    >
      {children}
    </button>
  );
}
