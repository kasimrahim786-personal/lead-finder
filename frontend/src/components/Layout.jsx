import { Outlet, NavLink, useNavigate } from "react-router-dom";
import { useAuth } from "@/context/AuthContext";
import { LayoutDashboard, Search, Mail, Settings, LogOut, Target, Shield } from "lucide-react";
import { Button } from "@/components/ui/button";

const baseNavItems = [
  { path: "/", label: "Dashboard", icon: LayoutDashboard, end: true },
  { path: "/leads", label: "Lead Search", icon: Search },
  { path: "/outreach", label: "Cold Outreach", icon: Mail },
  { path: "/settings", label: "Settings", icon: Settings },
];

export default function Layout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const handleLogout = () => {
    logout();
    navigate("/auth");
  };

  const navItems = user?.role === "admin"
    ? [...baseNavItems, { path: "/admin", label: "Admin", icon: Shield }]
    : baseNavItems;

  return (
    <div className="flex">
      <aside className="app-sidebar">
        {/* Logo */}
        <div className="p-5 border-b border-slate-100">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 bg-blue-600 rounded-lg flex items-center justify-center flex-shrink-0">
              <Target className="w-4 h-4 text-white" />
            </div>
            <div>
              <div className="font-bold text-sm text-slate-900 leading-tight">LeadFinder Pro</div>
              <div className="text-xs text-slate-500">B2B Sales Intelligence</div>
            </div>
          </div>
        </div>

        {/* Nav */}
        <nav className="flex-1 p-3 space-y-0.5 overflow-y-auto">
          {navItems.map(({ path, label, icon: Icon, end }) => (
            <NavLink
              key={path}
              to={path}
              end={end}
              className={({ isActive }) => `nav-link ${isActive ? "active" : ""}`}
              data-testid={`nav-${label.toLowerCase().replace(/\s+/g, '-')}`}
            >
              <Icon className="w-4 h-4 flex-shrink-0" />
              <span className="flex-1">{label}</span>
            </NavLink>
          ))}
        </nav>

        {/* User footer */}
        <div className="p-3 border-t border-slate-100">
          <div className="px-3 py-2 mb-1">
            <div className="text-xs font-semibold text-slate-900 truncate">{user?.full_name}</div>
            <div className="text-xs text-slate-500 truncate">{user?.email}</div>
          </div>
          <Button
            variant="ghost"
            size="sm"
            className="w-full justify-start gap-2 text-slate-500 hover:text-red-600 hover:bg-red-50"
            onClick={handleLogout}
            data-testid="logout-btn"
          >
            <LogOut className="w-4 h-4" />
            Sign out
          </Button>
        </div>
      </aside>

      <main className="app-main flex-1">
        <Outlet />
      </main>
    </div>
  );
}
