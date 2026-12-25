import {
  ChartNoAxesColumn,
  Inbox,
  LayoutDashboard,
  PackageSearch,
  SlidersHorizontal,
} from "lucide-react";

export const NAV_ITEMS = [
  { href: "/", label: "Overview", icon: LayoutDashboard },
  { href: "/cases", label: "NDR cases", icon: PackageSearch },
  { href: "/conversations", label: "Conversations", icon: Inbox },
  { href: "/analytics", label: "Analytics", icon: ChartNoAxesColumn },
  { href: "/brands", label: "Brand settings", icon: SlidersHorizontal },
] as const;
