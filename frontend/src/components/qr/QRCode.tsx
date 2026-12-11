import { useEffect, useState } from "react";
import QRCodeLib from "qrcode";

interface QRCodeProps {
  /** The data to encode (e.g. otpauth:// URI). */
  value: string;
  /** Pixel size of the rendered QR image (default 240). */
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
 * Renders a crisp, standards-compliant QR code image using the `qrcode` library
 * with pure high-contrast modules and a 4-module quiet zone for reliable scanning
 * in Google Authenticator and mobile camera apps.
 */
export function QRCode({
  value,
  size = 240,
  fgColor = "#000000",
  bgColor = "#ffffff",
  quietZone = 4,
  ariaLabel = "QR code",
}: QRCodeProps) {
  const [dataUrl, setDataUrl] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    QRCodeLib.toDataURL(value, {
      errorCorrectionLevel: "M",
      margin: Math.max(4, quietZone),
      width: Math.max(240, size),
      color: {
        dark: fgColor,
        light: bgColor === "transparent" ? "#00000000" : bgColor,
      },
    })
      .then((url) => {
        if (!cancelled) setDataUrl(url);
      })
      .catch(() => {
        if (!cancelled) setDataUrl(null);
      });
    return () => {
      cancelled = true;
    };
  }, [value, size, fgColor, bgColor, quietZone]);

  if (!dataUrl) {
    return (
      <div
        role="img"
        aria-label={ariaLabel}
        style={{ width: size, height: size, backgroundColor: bgColor }}
      />
    );
  }

  return (
    <img
      src={dataUrl}
      width={size}
      height={size}
      alt={ariaLabel}
      style={{ imageRendering: "pixelated", display: "block" }}
    />
  );
}
