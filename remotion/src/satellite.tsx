// Vector "satellite" earth for map videos (style bg.type === 'satellite'): no raster, all SVG filters.
// Ocean = deep teal gradient + bathymetry noise; land = base colour shaded by a noise relief (feDiffuseLighting).
import React from 'react';
import {AbsoluteFill} from 'remotion';
import type {Theme} from './theme';

export const isSat = (th: Theme) => th.st.bg.type === 'satellite';

export const SAT = {
  land: '#9a8a5e',       // dry terrain base; the relief filter adds green/brown variation
  border: 'rgba(255,255,255,0.9)',
  oceanTop: '#0f4f6e',
  oceanBottom: '#06223a',
};

/** <defs> with the terrain + soft-glow filters; reference as url(#{id}-terrain). Place once per <svg>. */
export const SatDefs: React.FC<{id: string; seed?: number}> = ({id, seed = 7}) => (
  <defs>
    <filter id={`${id}-terrain`} x="0" y="0" width="100%" height="100%" colorInterpolationFilters="sRGB">
      <feTurbulence type="fractalNoise" baseFrequency="0.018" numOctaves={5} seed={seed} result="n" />
      {/* vegetation tint: noise channel -> green/ochre patches */}
      <feColorMatrix in="n" type="matrix" values="0 0 0 0 0.36  0 0 0 0 0.46  0 0 0 0 0.22  1.6 0 0 0 -0.55" result="veg" />
      <feComposite in="veg" in2="SourceGraphic" operator="atop" result="tinted" />
      {/* relief shading from the same noise */}
      <feDiffuseLighting in="n" surfaceScale={4.5} diffuseConstant={1.15} lightingColor="#ffffff" result="light">
        <feDistantLight azimuth={225} elevation={42} />
      </feDiffuseLighting>
      <feBlend in="light" in2="tinted" mode="multiply" result="shaded" />
      <feComposite in="shaded" in2="SourceGraphic" operator="in" />
    </filter>
  </defs>
);

/** Full-frame ocean with slow bathymetry texture. */
export const SatOcean: React.FC<{seed?: number}> = ({seed = 3}) => (
  <AbsoluteFill>
    <svg width="100%" height="100%" viewBox="0 0 1080 1920" preserveAspectRatio="xMidYMid slice">
      <defs>
        <radialGradient id="sat-ocean" cx="50%" cy="42%" r="75%">
          <stop offset="0" stopColor={SAT.oceanTop} />
          <stop offset="1" stopColor={SAT.oceanBottom} />
        </radialGradient>
        <filter id="sat-bathy" x="0" y="0" width="100%" height="100%">
          <feTurbulence type="fractalNoise" baseFrequency="0.006 0.009" numOctaves={4} seed={seed} />
          <feColorMatrix type="matrix" values="0 0 0 0 0.25  0 0 0 0 0.65  0 0 0 0 0.8  0 0 0 0.55 -0.1" />
        </filter>
      </defs>
      <rect width={1080} height={1920} fill="url(#sat-ocean)" />
      <rect width={1080} height={1920} filter="url(#sat-bathy)" opacity={0.55} />
    </svg>
    <AbsoluteFill style={{background: 'radial-gradient(ellipse at center, transparent 55%, rgba(0,8,16,0.55) 100%)'}} />
  </AbsoluteFill>
);
