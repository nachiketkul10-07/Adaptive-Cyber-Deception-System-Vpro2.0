interface ShieldMarkProps {
  size?: number;
  className?: string;
}

/** The ADCS shield-and-lock identity mark. High-fidelity vector with double-contour glow. */
export function ShieldMark({ size = 40, className }: ShieldMarkProps) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 40 40"
      fill="none"
      className={className}
      role="img"
      aria-label="ADCS shield logo"
    >
      <defs>
        <linearGradient id="adcs-shield-grad" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stopColor="#19d3c5" stopOpacity="0.25" />
          <stop offset="100%" stopColor="#071218" stopOpacity="0.8" />
        </linearGradient>
        <filter id="adcs-glow" x="-20%" y="-20%" width="140%" height="140%">
          <feGaussianBlur stdDeviation="1.5" result="blur" />
          <feComposite in="SourceGraphic" in2="blur" operator="over" />
        </filter>
      </defs>
      {/* Outer Shield Outline */}
      <path
        d="M20 2.5 L35 8.5 V19 C35 28 28.5 34.5 20 37.5 C11.5 34.5 5 28 5 19 V8.5 Z"
        fill="url(#adcs-shield-grad)"
        stroke="#19d3c5"
        strokeWidth="1.8"
        filter="url(#adcs-glow)"
      />
      {/* Inner Contour */}
      <path
        d="M20 6 L31 10.3 V19 C31 26 25.8 31.2 20 33.7 C14.2 31.2 9 26 9 19 V10.3 Z"
        stroke="#19d3c5"
        strokeOpacity="0.4"
        strokeWidth="1"
        fill="none"
      />
      {/* Central Lock Graphic */}
      <rect x="14" y="18.5" width="12" height="9.5" rx="2" fill="#071218" stroke="#19d3c5" strokeWidth="1.8" />
      <path d="M16.2 18.5 V14.8 a3.8 3.8 0 0 1 7.6 0 V18.5" fill="none" stroke="#19d3c5" strokeWidth="1.8" strokeLinecap="round" />
      <circle cx="20" cy="22.5" r="1.5" fill="#e7b44a" />
      <path d="M20 24 V26" stroke="#e7b44a" strokeWidth="1.2" strokeLinecap="round" />
    </svg>
  );
}
