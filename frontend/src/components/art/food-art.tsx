import { SHAPES, type ShapeName } from "./shapes";

export function PrintFilter() {
  return (
    <svg aria-hidden="true" width="0" height="0" className="absolute">
      <filter id="rough-print">
        <feTurbulence baseFrequency="0.05" numOctaves="2" seed="3" />
        <feDisplacementMap in="SourceGraphic" scale="3" />
      </filter>
    </svg>
  );
}

export function FoodArt({ shape, className }: { shape: ShapeName; className?: string }) {
  const { ink, cut } = SHAPES[shape];
  return (
    <svg viewBox="0 0 100 100" aria-hidden="true" className={className}>
      <g filter="url(#rough-print)">
        {ink.map((path) => (
          <path key={path} d={path} fill="currentColor" />
        ))}
        <path d={cut} fill="var(--cut)" />
      </g>
    </svg>
  );
}
