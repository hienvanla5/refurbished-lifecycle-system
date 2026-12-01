import {
  BarChart3,
  FileClock,
  LayoutDashboard,
  PackageCheck,
  ReceiptText,
  ScanBarcode,
  ShieldCheck,
  Smartphone,
  Users,
  Wrench,
} from 'lucide-react';

const ICON_MAP = {
  LayoutDashboard,
  BarChart3,
  ScanBarcode,
  Smartphone,
  ShieldCheck,
  PackageCheck,
  ReceiptText,
  Wrench,
  Users,
  FileClock,
};

export function NavIcon({ name, size = 16 }) {
  const IconComponent = ICON_MAP[name] || LayoutDashboard;
  return <IconComponent size={size} strokeWidth={1.8} aria-hidden="true" />;
}
