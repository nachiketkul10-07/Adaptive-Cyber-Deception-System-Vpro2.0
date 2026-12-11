import { useEffect, useRef } from "react";

/**
 * Lightweight, pointer-events-none cybersecurity orbiting radar reticle
 * that smoothly follows the mouse cursor across all portals without
 * triggering React re-renders on mousemove.
 */
export function CyberCursorReticle() {
  const containerRef = useRef<HTMLDivElement>(null);
  const outerRingRef = useRef<HTMLDivElement>(null);
  const innerRingRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (typeof window === "undefined") return;
    if (window.matchMedia?.("(pointer: coarse)").matches) return;
    if (window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) return;

    let targetX = -100;
    let targetY = -100;
    let currentX = -100;
    let currentY = -100;
    let rafId = 0;
    let isVisible = false;
    let isLocked = false;

    function setOpacity(visible: boolean) {
      if (isVisible === visible) return;
      isVisible = visible;
      if (containerRef.current) {
        containerRef.current.style.opacity = visible ? "1" : "0";
      }
    }

    function setLockedState(locked: boolean) {
      if (isLocked === locked) return;
      isLocked = locked;
      if (outerRingRef.current) {
        outerRingRef.current.classList.toggle("scale-75", locked);
        outerRingRef.current.classList.toggle("scale-100", !locked);
        outerRingRef.current.classList.toggle("border-[#19d3a2]", locked);
      }
      if (innerRingRef.current) {
        innerRingRef.current.classList.toggle("scale-90", locked);
        innerRingRef.current.classList.toggle("scale-100", !locked);
        innerRingRef.current.classList.toggle("border-[#f43f5e]", locked);
      }
    }

    function onMouseMove(e: MouseEvent) {
      targetX = e.clientX;
      targetY = e.clientY;
      setOpacity(true);

      const target = e.target as HTMLElement | null;
      const interactive = Boolean(
        target?.closest("button, a, input, select, .cyber-card, .cyber-row"),
      );
      setLockedState(interactive);
    }

    function onMouseLeave() {
      setOpacity(false);
    }

    function animate() {
      if (isVisible) {
        currentX += (targetX - currentX) * 0.28;
        currentY += (targetY - currentY) * 0.28;
        if (containerRef.current) {
          containerRef.current.style.transform = `translate3d(${currentX}px, ${currentY}px, 0)`;
        }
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

  return (
    <div
      ref={containerRef}
      aria-hidden="true"
      style={{ opacity: 0, willChange: "transform" }}
      className="pointer-events-none fixed left-0 top-0 z-[9999] -ml-5 -mt-5 h-10 w-10"
    >
      {/* Outer Watermelon Mint dashed radar ring */}
      <div
        ref={outerRingRef}
        className="absolute inset-0 scale-100 rounded-full border border-dashed border-[#19d3a2]/75 transition-transform duration-150 cyber-orbit-cw"
      >
        <span className="absolute -top-1 left-1/2 h-1.5 w-1.5 -translate-x-1/2 rounded-full bg-[#19d3a2] shadow-[0_0_6px_#19d3a2]" />
      </div>

      {/* Inner Watermelon Coral complete highlighted circle */}
      <div
        ref={innerRingRef}
        className="absolute inset-1.5 scale-100 rounded-full border-2 border-[#fb7185]/90 shadow-[0_0_10px_rgba(244,63,94,0.55),inset_0_0_6px_rgba(244,63,94,0.25)] transition-transform duration-150 cyber-orbit-ccw"
      >
        <span className="absolute -bottom-1 left-1/2 h-1.5 w-1.5 -translate-x-1/2 rounded-full bg-[#fb7185] shadow-[0_0_8px_#f43f5e]" />
      </div>
    </div>
  );
}
