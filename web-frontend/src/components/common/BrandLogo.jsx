/**
 * Biểu tượng chính thức RefurbCheck — Mẫu Modular R (100% vector thuần, không phụ thuộc font).
 * Nguồn chuẩn: docs/brand/svg/refurbcheck-symbol-*.svg
 */
const PALETTES = {
  color: {
    spine: '#0F172A',
    bowl: '#0F766E',
    leg: '#14B8A6',
  },
  dark: {
    spine: '#F8FAFC',
    bowl: '#14B8A6',
    leg: '#5EEAD4',
  },
  mono: {
    spine: 'currentColor',
    bowl: 'currentColor',
    leg: 'currentColor',
  },
};

export function RefurbCheckSymbol({
  size = 24,
  variant = 'color',
  className,
  style,
  title,
}) {
  const colors = PALETTES[variant] || PALETTES.color;
  const decorative = !title;

  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      viewBox="0 0 256 256"
      width={size}
      height={size}
      className={className}
      style={{ display: 'block', flexShrink: 0, ...style }}
      role={decorative ? undefined : 'img'}
      aria-hidden={decorative ? 'true' : undefined}
      aria-label={decorative ? undefined : title}
    >
      {title ? <title>{title}</title> : null}
      <path
        fill={colors.spine}
        d="M 54 28 H 90 A 14 14 0 0 1 104 42 V 214 A 14 14 0 0 1 90 228 H 54 A 14 14 0 0 1 40 214 V 42 A 14 14 0 0 1 54 28 Z"
      />
      <path
        fill={colors.bowl}
        d="M 132 28 H 170 A 46 46 0 0 1 170 120 H 132 A 12 12 0 0 1 120 108 V 40 A 12 12 0 0 1 132 28 Z"
      />
      <path
        fill={colors.leg}
        d="M 120 146 Q 120 136 129.62 136.5 A 92 92 0 0 1 211.5 218.38 Q 212 228 202 228 H 162 Q 154 228 153.26 220.93 A 34 34 0 0 0 127.07 194.74 Q 120 194 120 184 Z"
      />
    </svg>
  );
}

/**
 * Ô biểu tượng bo góc Deep Slate (#0F172A) đồng bộ với Android App Icon & Sidebar tối.
 */
export function RefurbCheckBrandTile({ size = 38, radius = 10, bordered = false, style }) {
  const iconSize = Math.round(size * 0.64);
  return (
    <div
      style={{
        width: size,
        height: size,
        borderRadius: radius,
        backgroundColor: '#0F172A',
        border: bordered ? '1px solid rgba(94, 234, 212, 0.24)' : 'none',
        display: 'grid',
        placeItems: 'center',
        flexShrink: 0,
        ...style,
      }}
    >
      <RefurbCheckSymbol size={iconSize} variant="dark" />
    </div>
  );
}
