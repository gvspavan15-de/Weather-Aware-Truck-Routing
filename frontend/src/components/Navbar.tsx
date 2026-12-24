import React from "react";
import { NavLink, useNavigate } from "react-router-dom";
import { Bell, History, LogIn, LogOut, Map, ShieldAlert, User } from "lucide-react";
import { useAuth } from "../AuthContext";

export const Navbar: React.FC = () => {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const handleLogout = async () => {
    await logout();
    navigate("/");
  };

  return (
    <header className="navbar">
      <NavLink to="/" className="brand">
        <span className="brand-dots" aria-hidden="true">
          <span className="brand-dot" style={{ background: "#fb7185" }} />
          <span className="brand-dot" style={{ background: "#7dd3fc" }} />
          <span className="brand-dot" style={{ background: "#e2e8f0" }} />
        </span>
        <span>spotter</span>
        <span className="brand-sub">RouteGuard</span>
      </NavLink>

      <nav className="nav-links" aria-label="Main navigation">
        <NavLink to="/" end className={({ isActive }) => `nav-link ${isActive ? "active" : ""}`}>
          <Map size={15} />
          Route Planner
        </NavLink>
        <NavLink to="/alerts" className={({ isActive }) => `nav-link ${isActive ? "active" : ""}`}>
          <Bell size={15} />
          Email Alerts
        </NavLink>
        <NavLink to="/history" className={({ isActive }) => `nav-link ${isActive ? "active" : ""}`}>
          <History size={15} />
          Trip History
        </NavLink>
        <NavLink to="/rules" className={({ isActive }) => `nav-link ${isActive ? "active" : ""}`}>
          <ShieldAlert size={15} />
          Risk Rules
        </NavLink>
      </nav>

      <div className="nav-auth">
        {user ? (
          <>
            <NavLink to="/profile" className="btn btn-ghost-dark btn-sm">
              <User size={14} />
              <span>{user.first_name || user.username}</span>
            </NavLink>
            <button onClick={handleLogout} className="btn btn-ghost-dark btn-sm" title="Sign Out">
              <LogOut size={14} />
              Sign Out
            </button>
          </>
        ) : (
          <NavLink to="/auth" className="btn btn-accent btn-sm">
            <LogIn size={14} />
            Sign In / Register
          </NavLink>
        )}
      </div>
    </header>
  );
};
