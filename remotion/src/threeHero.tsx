import React from 'react';
import {ThreeCanvas} from '@remotion/three';
import {useCurrentFrame} from 'remotion';

const Orb: React.FC<{color: string; accent: string}> = ({color, accent}) => {
  const frame = useCurrentFrame();
  return (
    <>
      <ambientLight intensity={1.15} />
      <directionalLight position={[3, 4, 5]} intensity={2.2} color={accent} />
      <pointLight position={[-4, -2, 3]} intensity={1.2} color={color} />
      <mesh rotation={[0.16 + Math.sin(frame / 48) * 0.08, frame / 85, 0]}>
        <icosahedronGeometry args={[1.55, 3]} />
        <meshStandardMaterial color={color} metalness={0.48} roughness={0.3} />
      </mesh>
      <mesh rotation={[0.7, -frame / 120, 0.25]}>
        <torusGeometry args={[2.05, 0.025, 12, 96]} />
        <meshBasicMaterial color={accent} transparent opacity={0.72} />
      </mesh>
    </>
  );
};

/** A deterministic, frame-driven 3D hero for spatial ideas such as globe, orbit, scale and discovery. */
export const ThreeOrb: React.FC<{
  x?: number;
  y?: number;
  size?: number;
  color?: string;
  accent?: string;
}> = ({x = 190, y = 610, size = 700, color = '#2d9cdb', accent = '#f5c542'}) => (
  <div style={{position: 'absolute', left: x, top: y, width: size, height: size, pointerEvents: 'none'}}>
    <ThreeCanvas
      width={size}
      height={size}
      camera={{position: [0, 0, 5.6], fov: 38}}
      gl={{alpha: true, antialias: true}}
      style={{width: '100%', height: '100%'}}
    >
      <Orb color={color} accent={accent} />
    </ThreeCanvas>
  </div>
);
