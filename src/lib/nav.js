import {
  LayoutDashboard,
  Inbox,
  Siren,
  Map as MapIcon,
  Network,
  Sparkles,
  ListChecks,
  Boxes,
  History,
  FileText,
  FlaskConical,
  Settings,
} from "lucide-react";

export const NAV_ITEMS = [
  { to: "/", key: "nav.command", icon: LayoutDashboard, exact: true },
  { to: "/reports", key: "nav.reports", icon: Inbox },
  { to: "/incidents", key: "nav.incidents", icon: Siren },
  { to: "/map", key: "nav.map", icon: MapIcon },
  { to: "/correlation", key: "nav.correlation", icon: Network },
  { to: "/assistant", key: "nav.assistant", icon: Sparkles },
  { to: "/tasks", key: "nav.tasks", icon: ListChecks },
  { to: "/resources", key: "nav.resources", icon: Boxes },
  { to: "/timeline", key: "nav.timeline", icon: History },
  { to: "/sitreps", key: "nav.sitreps", icon: FileText },
  { to: "/simulation", key: "nav.simulation", icon: FlaskConical },
  { to: "/settings", key: "nav.settings", icon: Settings },
];

export const OPS_ROLES = ["commander", "ops_manager", "soc_analyst", "erc", "field_operator", "observer"];

export const ROLE_PERMISSIONS = {
  commander: { approve: true, edit: true, create: true, assign: true },
  ops_manager: { approve: true, edit: true, create: true, assign: true },
  soc_analyst: { approve: false, edit: true, create: true, assign: false },
  erc: { approve: false, edit: true, create: true, assign: true },
  field_operator: { approve: false, edit: true, create: true, assign: false },
  observer: { approve: false, edit: false, create: false, assign: false },
};

export function permissionsFor(opsRole) {
  return ROLE_PERMISSIONS[opsRole] || ROLE_PERMISSIONS.observer;
}