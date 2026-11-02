import React, { useState, useRef, useEffect } from 'react';
import { useAuth } from '../contexts/AuthContext';
import { useNavigate } from 'react-router';
import { User, FileText, LogOut, ChevronDown } from 'lucide-react';

const UserProfile = () => {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [isDropdownOpen, setIsDropdownOpen] = useState(false);
  const dropdownRef = useRef(null);

  useEffect(() => {
    const handleClickOutside = (event) => {
      if (dropdownRef.current && !dropdownRef.current.contains(event.target)) {
        setIsDropdownOpen(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  const handleLogout = async () => {
    const result = await logout();
    if (result?.stale) return;
    setIsDropdownOpen(false);
  };

  const getInitials = (username) => username ? username.charAt(0).toUpperCase() : 'U';

  return (
    <div className="relative" ref={dropdownRef}>
      <button
        onClick={() => setIsDropdownOpen(!isDropdownOpen)}
        className="flex items-center gap-2 group"
      >
        {/* Avatar with glow */}
        <div className="relative">
          <div className="absolute inset-0 bg-primary   rounded-full blur opacity-40 group-hover:opacity-70 transition-opacity"></div>
          <div className="relative w-8 h-8 bg-primary   rounded-full flex items-center justify-center text-foreground font-semibold text-sm ring-1 ring-primary/30">
            {getInitials(user?.username)}
          </div>
        </div>
        <span className="hidden md:block text-sm text-foreground group-hover:text-foreground transition-colors">{user?.username}</span>
        <ChevronDown className={`h-3.5 w-3.5 text-muted-foreground transition-transform duration-200 ${isDropdownOpen ? 'rotate-180' : ''}`} />
      </button>

      {isDropdownOpen && (
        <div className="absolute right-0 mt-3 w-52 bg-background border border-border rounded-xl shadow-2xl shadow-black/60 z-50 overflow-hidden">
          {/* Top glow accent */}
          <div className="absolute inset-x-0 top-0 h-px bg-primary   "></div>

          {/* User info */}
          <div className="px-4 py-3 border-b border-border">
            <p className="text-sm font-semibold text-foreground">{user?.username}</p>
            <p className="text-xs text-muted-foreground truncate">{user?.email}</p>
          </div>

          {/* Navigation */}
          <div className="py-1">
            <button
              onClick={() => { setIsDropdownOpen(false); navigate('/profile'); }}
              className="w-full flex items-center gap-3 px-4 py-2.5 text-sm text-muted-foreground hover:text-foreground hover:bg-muted transition-colors"
            >
              <User className="h-4 w-4 text-muted-foreground" />
              Profile Settings
            </button>
            <button
              onClick={() => { setIsDropdownOpen(false); navigate('/assessment-history'); }}
              className="w-full flex items-center gap-3 px-4 py-2.5 text-sm text-muted-foreground hover:text-foreground hover:bg-muted transition-colors"
            >
              <FileText className="h-4 w-4 text-muted-foreground" />
              Assessment History
            </button>
          </div>

          {/* Sign out */}
          <div className="border-t border-border py-1">
            <button
              onClick={handleLogout}
              className="w-full flex items-center gap-3 px-4 py-2.5 text-sm text-red-700 hover:text-red-700 hover:bg-red-500/5 transition-colors"
            >
              <LogOut className="h-4 w-4" />
              Sign Out
            </button>
          </div>
        </div>
      )}
    </div>
  );
};

export default UserProfile;

