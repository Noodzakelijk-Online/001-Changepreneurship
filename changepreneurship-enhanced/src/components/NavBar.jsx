import React from "react";
import { useNavigate, useLocation, Link } from "react-router";
import { Button } from "@/components/ui/button.jsx";
import { Brain, Home, ArrowLeft } from "lucide-react";
import { useAuth } from "../contexts/AuthContext";
import { prefetchRoute } from "../lib/routePrefetch.js";

const NavBar = () => {
  const navigate = useNavigate();
  const location = useLocation();
  const { isAuthenticated } = useAuth();

  if (location.pathname === "/") return null;

  return (
    <header className="sticky top-0 w-full z-40 bg-background backdrop-blur-lg border-b border-primary/20">
      <div className="container mx-auto flex items-center justify-between gap-2 p-4">
        <div className="flex gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={() => navigate(-1)}
            aria-label="Go back"
            className="border-border text-foreground hover:bg-card hover:text-foreground"
          >
            <ArrowLeft className="h-4 w-4 mr-2" />
            Back
          </Button>
          <Button
            variant="outline"
            size="sm"
            onClick={() => navigate("/")}
            aria-label="Go home"
            className="border-border text-foreground hover:bg-card hover:text-foreground"
          >
            <Home className="h-4 w-4 mr-2" />
            Home
          </Button>
        </div>
        
        {isAuthenticated && (
          <div className="flex gap-2">
            <Link
              to="/ai-insights"
              onMouseEnter={() => prefetchRoute('/ai-insights')}
              onFocus={() => prefetchRoute('/ai-insights')}
            >
              <Button
                variant={location.pathname.includes('/ai-insights') || location.pathname.includes('/dashboard/executive-summary') ? "default" : "outline"}
                size="sm"
                className={location.pathname.includes('/ai-insights') || location.pathname.includes('/dashboard/executive-summary')
                  ? "bg-primary hover:bg-primary/90 text-primary-foreground border-0"
                  : "border-border text-foreground hover:bg-card hover:text-foreground"}
              >
                <Brain className="h-4 w-4 mr-2" />
                AI Insights
              </Button>
            </Link>
          </div>
        )}
      </div>
    </header>
  );
};

export default NavBar;
