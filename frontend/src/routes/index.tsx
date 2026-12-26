import { createBrowserRouter, Navigate } from "react-router-dom";
import { MainLayout } from "@/layouts/MainLayout";
import { RequireAuth } from "@/auth/AuthProvider";
import AuthPage from "@/pages/auth/AuthPage";
import MissionControl from "@/pages/MissionControl";
import Agents from "@/pages/Agents";
import Tools from "@/pages/Tools";
import NotFound from "@/pages/NotFound";
import Workflows from "@/pages/Workflows";
import Memory from "@/pages/Memory";
import Knowledge from "@/pages/Knowledge";
import Analytics from "@/pages/Analytics";
import ExecutionHistory from "@/pages/ExecutionHistory";
import Settings from "@/pages/Settings";

export const router = createBrowserRouter([
  { path: "/login", element: <AuthPage mode="login" /> },
  { path: "/register", element: <AuthPage mode="register" /> },
  {
    path: "/", element: <RequireAuth><MainLayout /></RequireAuth>,
    children: [
      { index: true, element: <Navigate to="/mission-control" replace /> },
      { path: "mission-control", element: <MissionControl /> },
      { path: "agents", element: <Agents /> },
      { path: "workflows", element: <Workflows /> },
      { path: "memory", element: <Memory /> },
      { path: "knowledge", element: <Knowledge /> },
      { path: "tools", element: <Tools /> },
      { path: "analytics", element: <Analytics /> },
      { path: "execution-history", element: <ExecutionHistory /> },
      { path: "settings", element: <Settings /> },
      { path: "*", element: <NotFound /> },
    ],
  },
]);
