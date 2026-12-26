import { QueryClientProvider } from "@tanstack/react-query";
import { RouterProvider } from "react-router-dom";
import { ThemeProvider } from "@/providers/theme-provider";
import { queryClient } from "@/lib/queryClient";
import { router } from "@/routes";
import { AuthProvider } from "@/auth/AuthProvider";

function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
      <ThemeProvider defaultTheme="dark" storageKey="agentforge-theme">
        <RouterProvider router={router} />
      </ThemeProvider>
      </AuthProvider>
    </QueryClientProvider>
  );
}

export default App;
