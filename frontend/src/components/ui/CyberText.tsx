import { useEffect, useRef, useState } from "react";

const HEX_GLYPHS = "0123456789ABCDEF#$%";

interface CyberTextProps {
  text: string;
  className?: string;
}

/**
 * Renders text normally at rest and triggers a brief 180ms hex-cipher
 * decryption scramble on mouse hover.
 */
export function CyberText({ text, className }: CyberTextProps) {
  const [display, setDisplay] = useState(text);
  const timerRef = useRef<number | null>(null);

  useEffect(() => {
    setDisplay(text);
    return () => {
      if (timerRef.current) window.clearInterval(timerRef.current);
    };
  }, [text]);

  function handleMouseEnter() {
    if (typeof window !== "undefined" && window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) {
      return;
    }
    if (timerRef.current) window.clearInterval(timerRef.current);

    let frame = 0;
    const totalFrames = 6;
    timerRef.current = window.setInterval(() => {
      frame += 1;
      if (frame >= totalFrames) {
        if (timerRef.current) window.clearInterval(timerRef.current);
        timerRef.current = null;
        setDisplay(text);
        return;
      }
      const revealCount = Math.floor((frame / totalFrames) * text.length);
      const scrambled = text
        .split("")
        .map((ch, idx) => {
          if (ch === " " || idx < revealCount) return ch;
          return HEX_GLYPHS[Math.floor(Math.random() * HEX_GLYPHS.length)];
        })
        .join("");
      setDisplay(scrambled);
    }, 30);
  }

  return (
    <span onMouseEnter={handleMouseEnter} className={className}>
      {display}
    </span>
  );
}
