import { useLayoutEffect, useRef } from "react";

import { dollars } from "@/lib/format";

const DURATION_MS = 700;

export function CountUp({ cents }: { cents: number }) {
  const shown = useRef<HTMLSpanElement>(null);

  useLayoutEffect(() => {
    const element = shown.current;
    if (!element || matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const start = performance.now();
    let frame = 0;
    const draw = (now: number) => {
      const progress = Math.min(Math.max((now - start) / DURATION_MS, 0), 1);
      element.textContent = dollars(Math.round(cents * (1 - (1 - progress) ** 3)));
      if (progress < 1) frame = requestAnimationFrame(draw);
    };
    draw(start);
    return () => {
      cancelAnimationFrame(frame);
      element.textContent = dollars(cents);
    };
  }, [cents]);

  return (
    <>
      <span ref={shown} aria-hidden="true">{dollars(cents)}</span>
      <span className="sr-only">{dollars(cents)}</span>
    </>
  );
}
