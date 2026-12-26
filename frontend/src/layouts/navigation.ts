
import type { LucideIcon } from "lucide-react";

import {
  Radar,
  Bot,
  Workflow,
  Wrench,
  Brain,
  BookOpen,
  History,
  Activity,
  Settings,
} from "lucide-react";

export interface NavItem {
  label: string;
  path: string;
  icon: LucideIcon;
}

export const primaryNavItems: NavItem[] = [
  {
    label: "Mission Control",
    path: "/mission-control",
    icon: Radar,
  },
  {
    label: "Agents",
    path: "/agents",
    icon: Bot,
  },
  {
    label: "Workflows",
    path: "/workflows",
    icon: Workflow,
  },
  {
    label: "Tools",
    path: "/tools",
    icon: Wrench,
  },
  {
    label: "Memory",
    path: "/memory",
    icon: Brain,
  },
  {
    label: "Knowledge",
    path: "/knowledge",
    icon: BookOpen,
  },
  {
    label: "Execution History",
    path: "/execution-history",
    icon: History,
  },
  {
    label: "Analytics",
    path: "/analytics",
    icon: Activity,
  },
];

export const settingsNavItem: NavItem = {
  label: "Settings",
  path: "/settings",
  icon: Settings,
};
