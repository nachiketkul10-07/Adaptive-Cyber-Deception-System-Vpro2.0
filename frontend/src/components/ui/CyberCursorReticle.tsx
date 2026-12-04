import { useEffect, useRef, useState } from "react";

/**
 * Lightweight, pointer-events-none cybersecurity orbiting radar reticle
 * that smoothly follows the mouse cursor across all portals.
 */
export function CyberCursorReticle() {
  const containerRef = useRef<HTMLDivElement>(null);
  const [visible, setVisible] = useState(false);
  const [locked, setLocked] = useState(false);

  useEffect(() => {
    if (typeof window === "undefined") return;
    if (window.matchMedia?.("(pointer: coarse)").matches) return;
    if (window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) return;

    let targetX = -100;
    let targetY = -100;
    let currentX = -100;
    let currentY = -100;
    let rafId = 0;

    function onMouseMove(e: MouseEvent) {
      targetX = e.clientX;
      targetY = e.clientY;
      setVisible(true);

      const target = e.target as HTMLElement | null;
      const isInteractive = Boolean(
        target?.closest("button, a, input, select, .cyber-card, .cyber-row"),
      );
      setLocked(isInteractive);
    }

    function onMouseLeave() {
      setVisible(false);
    }

    function animate() {
      currentX += (targetX - currentX) * 0.22;
      currentY += (targetY - currentY) * 0.22;
      if (containerRef.current) {
        containerRef.current.style.transform = `translate3d(${currentX}px, ${currentY}px, 0)`;
      }
      rafId = window.requestAnimationFrame(animate);
    }

    window.addEventListener("mousemove", onMouseMove, { passive: true });
    document.addEventListener("mouseleave", onMouseLeave);
    rafId = window.requestAnimationFrame(animate);

    return () => {
      window.removeEventListener("mousemove", onMouseMove);
      document.removeEventListener("mouseleave", onMouseLeave);
      window.cancelAnimationFrame(rafId);
    };
  }, []);

  if (!visible) return null;

  return (
    <div
      ref={containerRef}
      aria-hidden="true"
      className="pointer-events-none fixed left-0 top-0 z-50 -ml-5 -mt-5 h-10 w-10"
    >
      {/* Outer Watermelon Mint dashed radar ring */}
      <div
        className={`absolute inset-0 rounded-full border border-dashed border-[#19d3a2]/75 transition-transform duration-200 ${
          locked ? "scale-75 border-[#19d3a2]" : "scale-100"
        } cyber-orbit-cw`}
      >
        <span className="absolute -top-1 left-1/2 h-1.5 w-1.5 -translate-x-1/2 rounded-full bg-[#19d3a2] shadow-[0_0_6px_#19d3a2]" />
      </div>

      {/* Inner Watermelon Coral counter-rotating targeting arc */}
      <div
        className={`absolute inset-1.5 rounded-full border-2 border-transparent border-t-[#fb7185]/85 border-r-[#fb7185]/45 transition-transform duration-200 ${
          locked ? "scale-90 border-t-[#f43f5e]" : "scale-100"
        } cyber-orbit-ccw`}
      />
    </div>
  );
}
