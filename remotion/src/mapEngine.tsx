import React, {useMemo} from 'react';
import {Easing, interpolate, spring, staticFile} from 'remotion';
import {rgba} from './theme';
import {MAP_LENS} from './layout';
import {SAT, SatDefs} from './satellite';
import type {MapCountryShape, MapFeature, MapSplit, MapWaypoint} from './mapOverlay';

/**
 * Vector map engine (SVG, offline, deterministic).
 * Layers: sea gradient + parallax topographic contours + graticule -> context land (hatched) -> target land
 * (gradient, coastal glow, procedural terrain texture) -> city halo -> animated route (curved arc, arrowhead,
 * travelling dot) -> pins that drop with a spring -> magnifier lens for tiny places.
 * A city/capital subject highlights a halo around the city and only dims-in its country, never floods the whole country.
 */

export type MapCam = {tx: number; ty: number; z: number};

type Colors = {accent: string; accent2: string; text: string; sea0: string; sea1: string; ctxFill: string; ctxStroke: string; sat?: boolean; hl?: string};

export type MapViewportProps = {
  frame: number;
  fps: number;
  vw: number;
  vh: number;
  height: number;
  ctxPath: string;
  countries: MapCountryShape[];
  waypoints: MapWaypoint[];
  activeIdx: number;
  prevWp: {x: number; y: number; name_ar?: string} | null;
  camTransition: number;
  features: MapFeature[];
  routeLabel?: string;
  stickers?: {emoji: string; x: number; y: number; slot: number; trigger_frame: number}[];  // distance exactly as the narration says it (e.g. "2,440 كم")
  split?: MapSplit | null;
  main: MapCam;
  lens: MapCam | null; // zoomed view shown in the magnifier when the place is tiny
  lensC: {cx: number; cy: number}; // lens centre inside the VISIBLE part of the viewBox
  lensFade?: number; // 1 = lens fully shown, 0 = gone (satellite videos fade it out after a short hold)
  colors: Colors;
  font: string;
  uid: string;
};

const CITY_KINDS = new Set(['capital', 'city', 'landmark']);
/** Places shown as a big name on the land/sea itself (satellite maps): no pin. */
/** Where stickers sit around their place (map units at zoom 1), clear of the pin and its label. */
const STICKER_SLOTS: [number, number][] = [[92, -78], [-96, -58], [84, 74]];
const AREA_KINDS = new Set(['country', 'continent', 'ocean', 'sea', 'region', 'empire', 'globe']);

const hash = (s: string) => {
  let h = 2166136261;
  for (let i = 0; i < s.length; i++) h = Math.imul(h ^ s.charCodeAt(i), 16777619);
  return Math.abs(h) % 1000;
};

const bez = (p0: number, c: number, p1: number, t: number) => (1 - t) * (1 - t) * p0 + 2 * (1 - t) * t * c + t * t * p1;

/** Teardrop marker, tip at (0,0). */
const PIN_PATH = 'M0 0 C-9 -12 -15 -20 -15 -28 A15 15 0 1 1 15 -28 C15 -20 9 -12 0 0 Z';

/** Satellite maps: the place name in big white type with a dark outline, on the land (areas) or beside the pin (cities). */
const BoldLabel: React.FC<{wp: MapWaypoint; area: boolean; lp: number; z: number; font: string; bounds: number[]; vh: number}> = ({wp, area, lp, z, font, bounds, vh}) => {
  const name = wp.name_ar || '';
  if (!name || lp < 4) return null;
  const k = Math.min(1, (lp - 4) / 8);
  const pop = 0.82 + 0.18 * (1 - Math.pow(1 - k, 3));
  const fs = (area ? Math.max(24, Math.min(54, 420 / Math.max(5, name.length))) : 25) / z;  // area names dominate, city names read beside the pin
  const half = name.length * fs * 0.19 + 14 / z;  // measured: bold Arabic runs ~0.32 fs per character
  const [x0, x1, y0, y1] = bounds;
  const x = Math.max(x0 + half, Math.min(x1 - half, wp.x));
  const y0p = area ? wp.y : wp.y > vh * 0.45 ? wp.y - 50 / z : wp.y + 30 / z;
  const y = Math.max(y0 + fs, Math.min(y1 - fs, y0p));
  return (
    <text x={x} y={y} textAnchor="middle" dominantBaseline="middle" direction="rtl" fontFamily={font} fontWeight={900} fontSize={fs}
      fill="#ffffff" stroke="#0a1520" strokeWidth={fs * 0.18} strokeLinejoin="round" paintOrder="stroke" opacity={k}
      transform={`translate(${x} ${y}) scale(${pop.toFixed(3)}) translate(${-x} ${-y})`} style={{letterSpacing: 0}}>
      {name}
    </text>
  );
};

const Defs: React.FC<{uid: string; c: Colors; seed: number}> = ({uid, c, seed}) => (
  <defs>
    <radialGradient id={`${uid}sea`} cx="50%" cy="48%" r="75%">
      <stop offset="0%" stopColor={c.sea0} />
      <stop offset="100%" stopColor={c.sea1} />
    </radialGradient>
    <linearGradient id={`${uid}land`} x1="0%" y1="0%" x2="100%" y2="100%">
      {/* near-solid: a 0.6-opacity accent over the ocean washed out into a pale block */}
      <stop offset="0%" stopColor={c.accent} stopOpacity={0.95} />
      <stop offset="100%" stopColor={c.accent2} stopOpacity={0.8} />
    </linearGradient>
    <radialGradient id={`${uid}halo`} cx="50%" cy="50%" r="50%">
      <stop offset="0%" stopColor={c.accent} stopOpacity={0.55} />
      <stop offset="60%" stopColor={c.accent} stopOpacity={0.16} />
      <stop offset="100%" stopColor={c.accent} stopOpacity={0} />
    </radialGradient>
    <pattern id={`${uid}hatch`} width="9" height="9" patternUnits="userSpaceOnUse" patternTransform="rotate(35)">
      <line x1="0" y1="0" x2="0" y2="9" stroke={c.ctxStroke} strokeOpacity={0.5} strokeWidth="1.4" />
    </pattern>
    <filter id={`${uid}glow`} x="-25%" y="-25%" width="150%" height="150%">
      <feGaussianBlur stdDeviation="4" result="b" />
      <feMerge><feMergeNode in="b" /><feMergeNode in="SourceGraphic" /></feMerge>
    </filter>
    <filter id={`${uid}soft`} x="-30%" y="-30%" width="160%" height="160%">
      <feGaussianBlur stdDeviation="9" />
    </filter>
    <filter id={`${uid}terrain`} x="0%" y="0%" width="100%" height="100%" filterUnits="objectBoundingBox">
      <feTurbulence type="fractalNoise" baseFrequency="0.022 0.03" numOctaves="3" seed={seed} result="n" />
      <feColorMatrix in="n" type="matrix" values="0 0 0 0 1  0 0 0 0 1  0 0 0 0 1  0.9 0.9 0.9 0 -1.15" />
    </filter>
    <filter id={`${uid}shadow`} x="-50%" y="-50%" width="200%" height="200%">
      <feDropShadow dx="0" dy="2" stdDeviation="2.4" floodColor="#000" floodOpacity="0.7" />
    </filter>
  </defs>
);

const Sea: React.FC<{p: MapViewportProps; cam: MapCam; waves: string[]}> = ({p, cam, waves}) => (
  <>
    <rect width={p.vw} height={p.vh} fill={`url(#${p.uid}sea)`} />
    {/* parallax topographic contours: move at 35% of the camera so the land feels in front of the sea */}
    <g transform={`translate(${(cam.tx * 0.35).toFixed(1)} ${(cam.ty * 0.35).toFixed(1)})`} opacity={0.5}>
      {waves.map((d, i) => <path key={i} d={d} fill="none" stroke={rgba([120, 190, 255] as any, 0.09)} strokeWidth={1.4} />)}
    </g>
    <g opacity={p.colors.sat ? 0 : 0.12}>
      {[0.25, 0.5, 0.75].map((r) => <line key={`gy${r}`} x1={0} y1={p.vh * r} x2={p.vw} y2={p.vh * r} stroke={p.colors.accent} strokeWidth={1.1} strokeDasharray="6 8" />)}
      {[0.2, 0.4, 0.6, 0.8].map((r) => <line key={`gx${r}`} x1={p.vw * r} y1={0} x2={p.vw * r} y2={p.vh} stroke={p.colors.accent} strokeWidth={1.1} strokeDasharray="6 8" />)}
    </g>
  </>
);

const World: React.FC<{p: MapViewportProps; cam: MapCam; seed: number; isLens?: boolean}> = ({p, cam, seed, isLens}) => {
  const {frame, fps, uid, colors, activeIdx, waypoints, countries, ctxPath, prevWp, camTransition} = p;
  const active = waypoints[activeIdx];
  const z = cam.z;
  const cityFocus = CITY_KINDS.has(active.kind);
  const regionFocus = active.kind === 'continent';
  const local = Math.max(0, frame - active.trigger_frame);
  // the stage svg is slice-fit (1080 wide): only the centre of the viewBox is on screen -> visible bounds in map units
  const fit = Math.max(1080 / p.vw, p.height / p.vh), ox = (p.vw - 1080 / fit) / 2, oy = (p.vh - p.height / fit) / 2;
  const x0 = (ox - cam.tx) / z, x1 = (p.vw - ox - cam.tx) / z, y0 = (oy - cam.ty) / z, y1 = (p.vh - oy - cam.ty) / z;

  // visible region in map coordinates (terrain texture is only generated for what is on screen)
  const vx = -cam.tx / z, vy = -cam.ty / z, vwz = p.vw / z, vhz = p.vh / z;

  // route: curved arc from the previous waypoint to the active one
  const route = (() => {
    if (!prevWp) return null;
    const dx = active.x - prevWp.x, dy = active.y - prevWp.y;
    const len = Math.hypot(dx, dy);
    if (len < 8) return null;
    const nx = -dy / len, ny = dx / len;
    let lift = Math.min(70, len * 0.28);
    if (ny * lift > 0) lift = -lift; // always bulge upward on screen
    const cx = (prevWp.x + active.x) / 2 + nx * lift;
    const cy = (prevWp.y + active.y) / 2 + ny * lift;
    const t = colors.sat
      ? interpolate(local, [0, 34], [0, 1], {easing: Easing.bezier(0.45, 0, 0.2, 1), extrapolateLeft: 'clamp', extrapolateRight: 'clamp'})
      : Math.min(1, camTransition);
    const px = bez(prevWp.x, cx, active.x, t), py = bez(prevWp.y, cy, active.y, t);
    const tx = 2 * (1 - t) * (cx - prevWp.x) + 2 * t * (active.x - cx);
    const ty = 2 * (1 - t) * (cy - prevWp.y) + 2 * t * (active.y - cy);
    return {cx, cy, d: `M${prevWp.x.toFixed(1)} ${prevWp.y.toFixed(1)} Q${cx.toFixed(1)} ${cy.toFixed(1)} ${active.x.toFixed(1)} ${active.y.toFixed(1)}`, px, py, ang: (Math.atan2(ty, tx) * 180) / Math.PI, t};
  })();

  // unique pins (a country + its capital share one pin)
  const pins: {wp: MapWaypoint; idx: number}[] = [];
  for (let i = 0; i <= activeIdx && i < waypoints.length; i++) {
    const w = waypoints[i];
    const at = pins.findIndex((u) => Math.hypot(u.wp.x - w.x, u.wp.y - w.y) < 4);
    if (at >= 0) pins[at] = {wp: CITY_KINDS.has(pins[at].wp.kind) ? pins[at].wp : w, idx: i};
    else pins.push({wp: w, idx: i});
  }

  const pulse = ((frame - active.trigger_frame) % 40) / 40;
  const routeColor = (active as any).arrow === 'attack' ? '#ef4444' : colors.accent2;

  return (
    <g transform={`translate(${cam.tx.toFixed(1)} ${cam.ty.toFixed(1)}) scale(${z.toFixed(3)})`}>
      {colors.sat && <SatDefs id={`${uid}s`} seed={seed % 97} />}
      {ctxPath ? (
        <>
          <path d={ctxPath} fill={colors.sat ? SAT.land : colors.ctxFill} stroke={colors.sat ? SAT.border : colors.ctxStroke} strokeWidth={(colors.sat ? 1.6 : 1.1) / z} filter={colors.sat ? `url(#${uid}s-terrain)` : undefined} />
          {!colors.sat && <path d={ctxPath} fill={`url(#${uid}hatch)`} stroke="none" />}
        </>
      ) : null}

      {countries.map((c, ci) => {
        if (!c.d) return null;
        const target = regionFocus || !active.iso3 || c.iso3 === active.iso3;
        const fillOp = target ? (cityFocus ? 0.62 : 1) : 0.3;
        if (colors.sat) {
          // satellite: every country is terrain; the subject country gets a saturated wash + white edge (city focus keeps the terrain)
          const wash = target && !cityFocus;
          return (
            <g key={`${c.iso3}_${ci}`}>
              <path d={c.d} fill={SAT.land} filter={`url(#${uid}s-terrain)`} />
              {wash && <path d={c.d} fill={colors.hl || colors.accent2} fillOpacity={0.74} />}
              <path d={c.d} fill="none" stroke={SAT.border} strokeWidth={1.6 / z} strokeLinejoin="round" />
              {target && <path d={c.d} fill="none" stroke="#ffffff" strokeWidth={4 / z} strokeLinejoin="round" pathLength={1} strokeDasharray="1" strokeDashoffset={1 - Math.min(1, local / 30)} filter={`url(#${uid}glow)`} />}
            </g>
          );
        }
        return (
          <g key={`${c.iso3}_${ci}`}>
            {target && <path d={c.d} fill="none" stroke={colors.accent} strokeWidth={9 / z} strokeOpacity={0.22} filter={`url(#${uid}soft)`} />}
            <path d={c.d} fill={`url(#${uid}land)`} fillOpacity={fillOp} stroke={colors.accent} strokeOpacity={target ? 1 : 0.4} strokeWidth={(target ? 2.6 : 1.3) / z} strokeLinejoin="round" filter={target ? `url(#${uid}glow)` : undefined} />
          </g>
        );
      })}

      {/* procedural terrain texture on the highlighted land only (noise clipped by the country outlines) */}
      <clipPath id={`${uid}clip${isLens ? 'L' : 'M'}`}>
        {countries.filter((c) => c.d && (regionFocus || !active.iso3 || c.iso3 === active.iso3)).map((c, i) => <path key={i} d={c.d} />)}
      </clipPath>
      <g clipPath={`url(#${uid}clip${isLens ? 'L' : 'M'})`} opacity={colors.sat ? 0 : 0.34} style={{mixBlendMode: 'overlay'}}>
        <rect x={vx} y={vy} width={vwz} height={vhz} filter={`url(#${uid}terrain)`} />
      </g>

      {/* a dividing line cuts its country: two halves, two colours, labelled, the line drawn across */}
      {p.split && frame >= p.split.trigger_frame - 2 && (() => {
        const sp = p.split as MapSplit;
        const lp = Math.max(0, frame - sp.trigger_frame);
        const fin = Math.min(1, lp / 16);
        const drawLine = Math.min(1, lp / 30);
        const lab = (xy: number[], t: string, col: string, delay: number) => {
          const a = Math.min(1, Math.max(0, (lp - delay) / 12));
          return (
            <g key={t} transform={`translate(${xy[0]} ${xy[1]}) scale(${(1 / z).toFixed(3)})`} opacity={a}>
              <rect x={-58} y={-22} width={116} height={44} rx={22} fill="#040914" fillOpacity={0.86} stroke={col} strokeWidth={2.4} />
              <text x={0} y={9} textAnchor="middle" fontSize={26} fontWeight={800} fill="#ffffff" fontFamily={p.font}>{t}</text>
            </g>
          );
        };
        return (
          <g>
            <path d={sp.west_d} fill={colors.accent2} fillOpacity={0.62 * fin} stroke={colors.accent2} strokeWidth={1.4 / z} strokeOpacity={fin} />
            <path d={sp.east_d} fill={colors.accent} fillOpacity={0.62 * fin} stroke={colors.accent} strokeWidth={1.4 / z} strokeOpacity={fin} />
            <path d={sp.line_d} fill="none" stroke="#ffffff" strokeWidth={9 / z} strokeOpacity={0.22} strokeLinecap="round" strokeLinejoin="round" pathLength={1} strokeDasharray="1" strokeDashoffset={1 - drawLine} filter={`url(#${uid}soft)`} />
            <path d={sp.line_d} fill="none" stroke="#ffffff" strokeWidth={3.6 / z} strokeLinecap="round" strokeLinejoin="round" pathLength={1} strokeDasharray="1" strokeDashoffset={1 - drawLine} />
            {lab(sp.west_xy, sp.west_label, colors.accent2, 14)}
            {lab(sp.east_xy, sp.east_label, colors.accent, 22)}
          </g>
        );
      })()}

      {/* terrain / sea / region features: rivers draw themselves, lakes fill, areas are marked ellipses */}
      {p.features.map((f) => {
        const lp = Math.max(0, frame - f.trigger_frame);
        const fin = Math.min(1, lp / 14);
        if (frame < f.trigger_frame - 2) return null;
        const draw = Math.min(1, lp / 42);
        return (
          <g key={f.id} opacity={fin}>
            {f.shape === 'river' && f.d && (
              <>
                <path d={f.d} fill="none" stroke={colors.accent2} strokeWidth={9 / z} strokeOpacity={0.2} strokeLinecap="round" strokeLinejoin="round" filter={`url(#${uid}soft)`} />
                <path d={f.d} fill="none" stroke={colors.accent2} strokeWidth={3.4 / z} strokeLinecap="round" strokeLinejoin="round" pathLength={1} strokeDasharray="1" strokeDashoffset={1 - draw} filter={`url(#${uid}glow)`} />
              </>
            )}
            {f.shape === 'range' && f.d && (
              <>
                <path d={f.d} fill="none" stroke={f.line_kind === 'reference' ? colors.accent2 : colors.accent} strokeWidth={f.line_kind === 'reference' ? 2.4 / z : 7 / z} strokeOpacity={f.line_kind === 'reference' ? 0.8 : 0.28} strokeLinecap="round" strokeLinejoin="round" strokeDasharray={f.line_kind === 'reference' ? `${10 / z} ${8 / z}` : undefined} pathLength={f.line_kind === 'reference' ? undefined : 1} strokeDashoffset={f.line_kind === 'reference' ? undefined : 1 - draw} />
                {f.line_kind !== 'reference' && (f.pts || []).map((pt, i, arr) => {
                  const shown = Math.min(1, Math.max(0, draw * arr.length - i));   // ridge glyphs stand up one after the other along the range
                  if (shown <= 0) return null;
                  const h = (8 + ((i * 7) % 5) * 2) * shown;
                  return (
                    <g key={i} transform={`translate(${pt[0]} ${pt[1]}) scale(${(1 / z).toFixed(3)})`} filter={`url(#${uid}shadow)`}>
                      <path d={`M${-9} 0 L0 ${-h * 2.1} L${9} 0 Z`} fill={colors.accent} stroke="#040914" strokeWidth={1.8} />
                      <path d={`M${-3} ${-h * 1.4} L0 ${-h * 2.1} L${3} ${-h * 1.4} L0 ${-h * 1.55} Z`} fill="#fff" opacity={0.9} />
                    </g>
                  );
                })}
              </>
            )}
            {f.shape === 'lake' && f.d && <path d={f.d} fill={colors.accent2} fillOpacity={0.55} stroke={colors.accent2} strokeWidth={2 / z} filter={`url(#${uid}glow)`} />}
            {f.shape === 'city' && f.d && (
              <>
                {/* real city limits (OSM): a light fill, a soft halo, then the boundary line drawing itself on the word */}
                <path d={f.d} fill={colors.accent} fillOpacity={0.16 * draw} stroke="none" fillRule="evenodd" />
                <path d={f.d} fill="none" stroke={colors.accent} strokeWidth={10 / z} strokeOpacity={0.22} strokeLinejoin="round" pathLength={1} strokeDasharray="1" strokeDashoffset={1 - draw} filter={`url(#${uid}soft)`} />
                <path d={f.d} fill="none" stroke={colors.accent} strokeWidth={3.2 / z} strokeLinejoin="round" pathLength={1} strokeDasharray="1" strokeDashoffset={1 - draw} filter={`url(#${uid}glow)`} />
              </>
            )}
            {f.shape === 'area' && f.rx > 0 && (
              <>
                <ellipse cx={f.cx} cy={f.cy} rx={f.rx * (0.6 + 0.4 * draw)} ry={f.ry * (0.6 + 0.4 * draw)} fill={colors.accent} fillOpacity={0.14} stroke={colors.accent2} strokeWidth={2.4 / z} strokeDasharray={`${9 / z} ${8 / z}`} strokeDashoffset={-(frame * 0.6) / z} />
                {f.approx && <text x={f.cx} y={f.cy + f.ry + 22 / z} textAnchor="middle" fontSize={14 / z} fill={colors.text} opacity={0.75} fontFamily={p.font}>حدود تقريبية</text>}
              </>
            )}
            {f.shape === 'mountain' && (
              <g transform={`translate(${f.cx} ${f.cy}) scale(${(1 / z).toFixed(3)})`} filter={`url(#${uid}shadow)`}>
                <path d="M-26 0 L0 -46 L26 0 Z" fill={colors.accent} stroke="#040914" strokeWidth={2.4} />
                <path d="M-8 -26 L0 -46 L8 -26 L0 -30 Z" fill="#fff" opacity={0.9} />
              </g>
            )}
          </g>
        );
      })}

      {/* city halo: the subject is the city, not the whole country */}
      {cityFocus && (
        <g>
          <circle cx={active.x} cy={active.y} r={(52 + 6 * Math.sin(frame / 9)) / z} fill={`url(#${uid}halo)`} />
          <circle cx={active.x} cy={active.y} r={30 / z} fill="none" stroke={colors.accent} strokeWidth={1.6 / z} strokeDasharray={`${5 / z} ${7 / z}`} strokeOpacity={0.8} transform={`rotate(${(frame * 1.6) % 360} ${active.x} ${active.y})`} />
        </g>
      )}

      {route && colors.sat && (
        <g>
          {/* glowing self-drawing route: wide soft glow, coloured core, white hot centre, a bright head travelling on it */}
          <path d={route.d} fill="none" stroke={routeColor} strokeWidth={18 / z} strokeOpacity={0.35} strokeLinecap="round" pathLength={1} strokeDasharray="1" strokeDashoffset={1 - route.t} filter={`url(#${uid}soft)`} />
          <path d={route.d} fill="none" stroke={routeColor} strokeWidth={6 / z} strokeLinecap="round" pathLength={1} strokeDasharray="1" strokeDashoffset={1 - route.t} filter={`url(#${uid}glow)`} />
          <path d={route.d} fill="none" stroke="#ffffff" strokeWidth={2 / z} strokeLinecap="round" pathLength={1} strokeDasharray="1" strokeDashoffset={1 - route.t} />
          <circle cx={prevWp!.x} cy={prevWp!.y} r={7 / z} fill="#ffffff" stroke={routeColor} strokeWidth={3 / z} />
          {route.t < 1 && <circle cx={route.px} cy={route.py} r={9 / z} fill="#ffffff" filter={`url(#${uid}glow)`} />}
          {p.routeLabel && route.t >= 1 && (() => {
            const a = Math.min(1, (local - 34) / 8);
            const w = 320 / z, h = 52 / z;
            const half = (40 + 13 * p.routeLabel.length) / z;  // keep the pill inside the visible frame
            const mx = Math.max(x0 + half, Math.min(x1 - half, bez(prevWp!.x, route.cx, active.x, 0.5)));
            const my = Math.max(y0 + h, Math.min(y1 - h, bez(prevWp!.y, route.cy, active.y, 0.5)));
            return (
              <foreignObject x={mx - w / 2} y={my - h / 2} width={w} height={h} opacity={a} style={{overflow: 'visible'}}>
                <div dir="rtl" lang="ar" style={{width: '100%', height: '100%', display: 'flex', alignItems: 'center', justifyContent: 'center', transform: `scale(${(0.8 + 0.2 * a).toFixed(3)})`}}>
                  <span style={{color: '#fff', fontSize: Math.round(24 / z), fontWeight: 900, fontFamily: p.font, whiteSpace: 'nowrap', background: 'rgba(4,14,26,0.78)', border: `${(2 / z).toFixed(2)}px solid ${routeColor}`, borderRadius: 999, padding: `${(2 / z).toFixed(1)}px ${(14 / z).toFixed(1)}px`}}>
                  {p.routeLabel}</span>
                </div>
              </foreignObject>
            );
          })()}
        </g>
      )}
      {route && !colors.sat && (
        <g>
          <path d={route.d} fill="none" stroke={routeColor} strokeWidth={9 / z} strokeOpacity={0.18} strokeLinecap="round" pathLength={1} strokeDasharray="1" strokeDashoffset={1 - route.t} filter={`url(#${uid}soft)`} />
          <path d={route.d} fill="none" stroke={routeColor} strokeWidth={3.2 / z} strokeLinecap="round" pathLength={1} strokeDasharray="1" strokeDashoffset={1 - route.t} filter={`url(#${uid}glow)`} />
          <path d={route.d} fill="none" stroke="#fff" strokeWidth={1.1 / z} strokeLinecap="round" pathLength={1} strokeDasharray={`0.012 0.03`} strokeDashoffset={-(frame * 0.012)} opacity={0.85} />
          <g transform={`translate(${route.px.toFixed(1)} ${route.py.toFixed(1)}) rotate(${route.ang.toFixed(1)}) scale(${(1 / z).toFixed(3)})`}>
            <path d="M0 0 L-11 -6 L-11 6 Z" fill="#fff" opacity={route.t < 1 ? 1 : 0.0} />
          </g>
          <circle cx={prevWp!.x} cy={prevWp!.y} r={5 / z} fill="#e2e8f0" stroke={colors.accent2} strokeWidth={2 / z} />
        </g>
      )}

      {/* stickers: vector emoji beside the place, popping in on their word and bobbing gently (screen-size, any zoom) */}
      {!isLens && (p.stickers || []).map((st, i) => {
        const lp = frame - st.trigger_frame;
        if (lp < 0) return null;
        const pop = spring({frame: lp, fps, config: {damping: 10, stiffness: 170, mass: 0.6}});
        const [dx, dy] = STICKER_SLOTS[st.slot % STICKER_SLOTS.length];
        const size = 78 / z;
        const bob = Math.sin((frame + i * 17) / 11) * 2.2 / z;
        return (
          <g key={`st${i}`} transform={`translate(${st.x + dx / z} ${st.y + dy / z + bob}) scale(${pop.toFixed(3)}) rotate(${((1 - Math.min(1, pop)) * -18).toFixed(1)})`} filter={`url(#${uid}shadow)`}>
            <circle r={size * 0.6} fill="#ffffff" stroke="#0a1520" strokeWidth={size * 0.06} />
            <image href={staticFile(`emoji/${st.emoji}.svg`)} x={-size * 0.4} y={-size * 0.4} width={size * 0.8} height={size * 0.8} />
          </g>
        );
      })}

      {pins.map(({wp, idx}) => {
        const current = idx === activeIdx || Math.hypot(wp.x - active.x, wp.y - active.y) < 4;
        const lp = Math.max(0, frame - wp.trigger_frame);
        const drop = spring({frame: lp, fps, config: {damping: 9, stiffness: 150, mass: 0.6}});
        const lift = (1 - Math.min(1.15, drop)) * 80;
        const s = (current ? 1 : 0.7) / z;
        const badgeW = 150 / z, badgeH = 34 / z;
        const above = wp.y > p.vh * 0.45;
        const labelX = Math.max(-cam.tx / z + 8 / z, Math.min(-cam.tx / z + p.vw / z - badgeW - 8 / z, wp.x - badgeW / 2));
        const labelY = above ? wp.y - 62 / z - badgeH : wp.y + 14 / z;
        const areaName = colors.sat && AREA_KINDS.has(wp.kind);
        return (
          <g key={wp.id}>
            {colors.sat && current && !isLens && <BoldLabel wp={wp} area={areaName} lp={lp} z={z} font={p.font} bounds={[x0, x1, y0, y1]} vh={p.vh} />}
            {!areaName && current && lp > 6 && (
              <>
                <circle cx={wp.x} cy={wp.y} r={(10 + 34 * pulse) / z} fill="none" stroke="#fde047" strokeWidth={2.2 / z} opacity={(1 - pulse) * 0.85} />
                <circle cx={wp.x} cy={wp.y} r={(10 + 34 * ((pulse + 0.5) % 1)) / z} fill="none" stroke="#fde047" strokeWidth={1.6 / z} opacity={(1 - ((pulse + 0.5) % 1)) * 0.5} />
              </>
            )}
            {!areaName && <>
            <ellipse cx={wp.x} cy={wp.y} rx={9 * s * Math.min(1, drop)} ry={3.4 * s * Math.min(1, drop)} fill="#000" opacity={0.5} />
            <g transform={`translate(${wp.x} ${(wp.y - lift / z).toFixed(1)}) scale(${s.toFixed(3)})`} filter={`url(#${uid}shadow)`} opacity={Math.min(1, lp / 3)}>
              <path d={PIN_PATH} fill={current ? '#fde047' : '#cbd5e1'} stroke="#040914" strokeWidth={2.2} />
              <circle cx={0} cy={-28} r={6} fill="#040914" />
            </g>
            </>}
            {!colors.sat && current && !isLens && lp > 8 && (
              <foreignObject x={labelX} y={labelY} width={badgeW} height={badgeH} opacity={Math.min(1, (lp - 8) / 6)}>
                <div dir="rtl" lang="ar" style={{width: '100%', height: '100%', display: 'flex', alignItems: 'center', justifyContent: 'center', background: 'rgba(4,10,24,0.92)', border: `1.5px solid ${colors.accent}`, borderRadius: 999, color: '#fde047', fontSize: Math.round(17 / z), fontWeight: 900, fontFamily: p.font, boxShadow: '0 4px 12px rgba(0,0,0,0.65)', whiteSpace: 'nowrap', padding: '0 8px'}}>
                  {wp.name_ar}
                </div>
              </foreignObject>
            )}
          </g>
        );
      })}
    </g>
  );
};

export const MapViewport: React.FC<MapViewportProps> = (p) => {
  const seed = useMemo(() => hash(p.waypoints[0]?.id || 'map'), [p.waypoints]);
  const waves = useMemo(() => {
    const out: string[] = [];
    for (let row = -3; row < 9; row++) {
      let d = '';
      for (let x = -p.vw; x <= p.vw * 2; x += 40) {
        const y = row * 90 + 22 * Math.sin((x / 380) * Math.PI * 2 + row * 0.7);
        d += `${x === -p.vw ? 'M' : 'L'}${x} ${y.toFixed(1)} `;
      }
      out.push(d);
    }
    return out;
  }, [p.vw]);

  const lens = p.lens;
  // lens fades/scales in with the camera move; connector links the lens to the pin on the main map
  const lensIn = Math.min(1, p.camTransition * 1.4) * (p.lensFade ?? 1);
  const active = p.waypoints[p.activeIdx];
  const pinX = p.main.tx + active.x * p.main.z;
  const pinY = p.main.ty + active.y * p.main.z;
  const L = {cx: p.lensC.cx, cy: p.lensC.cy, r: MAP_LENS.r};
  const ang = Math.atan2(pinY - L.cy, pinX - L.cx);
  const edgeX = L.cx + Math.cos(ang) * L.r, edgeY = L.cy + Math.sin(ang) * L.r;

  return (
    <svg width="100%" height={p.height} viewBox={`0 0 ${p.vw} ${p.vh}`} preserveAspectRatio="xMidYMid slice" style={{display: 'block'}}>
      <Defs uid={p.uid} c={p.colors} seed={seed} />
      <Sea p={p} cam={p.main} waves={waves} />
      <World p={p} cam={p.main} seed={seed} />
      {lens && (
        <g opacity={lensIn}>
          <line x1={edgeX} y1={edgeY} x2={pinX} y2={pinY} stroke={p.colors.accent} strokeWidth={1.8} strokeDasharray="5 5" opacity={0.85} />
          <circle cx={pinX} cy={pinY} r={14} fill="none" stroke={p.colors.accent} strokeWidth={1.8} opacity={0.9} />
          <clipPath id={`${p.uid}lens`}><circle cx={L.cx} cy={L.cy} r={L.r} /></clipPath>
          <circle cx={L.cx} cy={L.cy} r={L.r + 6} fill="rgba(4,10,24,0.85)" />
          <g clipPath={`url(#${p.uid}lens)`}>
            <rect x={L.cx - L.r} y={L.cy - L.r} width={L.r * 2} height={L.r * 2} fill={`url(#${p.uid}sea)`} />
            <World p={p} cam={lens} seed={seed} isLens />
          </g>
          <circle cx={L.cx} cy={L.cy} r={L.r} fill="none" stroke={p.colors.accent} strokeWidth={4} />
          <circle cx={L.cx} cy={L.cy} r={L.r + 8} fill="none" stroke={p.colors.accent} strokeWidth={1.2} opacity={0.45} />
        </g>
      )}
    </svg>
  );
};
