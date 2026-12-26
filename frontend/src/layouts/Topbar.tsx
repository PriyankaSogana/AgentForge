import { ChevronRight, Menu } from "lucide-react";
import { cn } from "@/lib/utils";
import { useSidebar } from "@/providers/sidebar-provider";
import { usePageBreadcrumb } from "@/layouts/use-page-breadcrumb";
import { Button } from "@/components/ui/button";

export function Topbar() {
  const { setMobileOpen } = useSidebar();
  const { title, crumbs } = usePageBreadcrumb();
  return (
    <header className="glass glass-border sticky top-0 z-20 flex h-14 shrink-0 items-center gap-3 border-b px-4 md:px-6">
      <Button variant="ghost" size="icon" className="size-8 text-muted-foreground hover:text-foreground md:hidden" onClick={() => setMobileOpen(true)} aria-label="Open navigation"><Menu className="size-4" /></Button>
      <div className="flex min-w-0 items-center gap-1.5">
        {crumbs.map((crumb, i) => <span key={crumb.label} className="flex items-center gap-1.5">{i > 0 && <ChevronRight className="size-3.5 shrink-0 text-subtle-foreground" />}<span className={cn("truncate text-sm", i === crumbs.length - 1 ? "font-medium text-foreground" : "text-muted-foreground")}>{crumb.label}</span></span>)}
      </div>
      <span className="sr-only">{title}</span>
    </header>
  );
}
