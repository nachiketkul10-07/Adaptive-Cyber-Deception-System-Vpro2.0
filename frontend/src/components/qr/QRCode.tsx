import { useMemo } from "react";
import { encodeQR } from "./qr-encoder";

interface QRCodeProps {
  /** The data to encode (e.g. otpauth:// URI). */
  value: string;
  /** Pixel size of the rendered SVG (default 220). */
  size?: number;
  /** Color of the dark modules (default "#000000"). */
  fgColor?: string;
  /** Color of the light modules / background (default "#ffffff"). */
  bgColor?: string;
  /** Quiet zone modules around the QR code (default 4 per ISO/IEC 18004). */
  quietZone?: number;
  /** Accessible label for screen readers. */
  ariaLabel?: string;
}

/**
 * Renders a QR code as an inline SVG.
 *
 * Uses the zero-dependency encoder in `./qr-encoder.ts` strictly conforming
 * to ISO/IEC 18004:2015 for error correction, masking, format and version data.
 */
export function QRCode({
  value,
  size = 220,
  fgColor = "#000000",
  bgColor = "#ffffff",
  quietZone = 4,
  ariaLabel = "QR code",
}: QRCodeProps) {
  const { paths, viewBox } = useMemo(() => {
    const { modules, size: qrSize } = encodeQR(value);
    const full = qrSize + quietZone * 2;

    // Build a single <path> for all dark modules for efficient rendering
    const parts: string[] = [];
    for (let r = 0; r < qrSize; r++) {
      for (let c = 0; c < qrSize; c++) {
        if (modules[r][c]) {
          const x = c + quietZone;
          const y = r + quietZone;
          parts.push(`M${x},${y}h1v1h-1z`);
        }
      }
    }
    return { paths: parts.join(""), viewBox: `0 0 ${full} ${full}` };
  }, [value, quietZone]);

  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      viewBox={viewBox}
      width={size}
      height={size}
      role="img"
      aria-label={ariaLabel}
      style={{ imageRendering: "pixelated", shapeRendering: "crispEdges" }}
    >
      {bgColor !== "transparent" && (
        <rect width="100%" height="100%" fill={bgColor} />
      )}
      <path d={paths} fill={fgColor} />
    </svg>
  );
}
