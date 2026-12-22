import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import logo from "../assets/logo.png";
import { useAuthStore } from "../store/authStore";
import { useChatStore } from "../store/chatStore";

export default function Navbar() {
  const [menuOpen, setMenuOpen] = useState(false);
  const { isLoggedIn, user, logout } = useAuthStore();
  const resetChat = useChatStore((s) => s.reset);
  const navigate = useNavigate();

  const closeMenu = () => setMenuOpen(false);

  const handleLogout = () => {
    logout();
    resetChat();
    closeMenu();
    navigate('/');
  };

  return (
    <nav className="bg-black border-b border-gray-800 sticky top-0 z-50 shadow-lg">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="flex items-center justify-between h-16">

          {/* Logo */}
          <Link to="/" className="flex items-center gap-3">
            <img src={logo} alt="Career Debate Coach" className="h-15 w-auto object-contain" />
            <span className="hidden sm:block text-green-400 font-semibold text-lg tracking-wide">
              Career Debate Coach
            </span>
          </Link>

          {/* Desktop Menu */}
          <div className="hidden md:flex items-center gap-6">
            <Link to="/" className="text-gray-300 hover:text-green-400 transition duration-200">Home</Link>
            <Link to="/features" className="text-gray-300 hover:text-green-400 transition duration-200">Features</Link>
            <Link to="/about" className="text-gray-300 hover:text-green-400 transition duration-200">About</Link>

            {isLoggedIn ? (
              <>
                <span className="text-gray-400 text-sm border border-gray-700 rounded-lg px-3 py-1">
                  👤 {user?.name}
                </span>
                <Link to="/chat" className="bg-green-600 hover:bg-green-700 text-white px-5 py-2 rounded-lg transition duration-200 shadow">
                  Debate
                </Link>
                <button
                  onClick={handleLogout}
                  className="text-gray-300 hover:text-red-400 border border-gray-700 hover:border-red-700 px-4 py-2 rounded-lg transition duration-200 text-sm"
                >
                  Logout
                </button>
              </>
            ) : (
              <>
                <Link to="/login" className="text-gray-300 hover:text-green-400 border border-gray-700 px-4 py-2 rounded-lg transition duration-200 text-sm">
                  Sign In
                </Link>
                <Link to="/register" className="bg-green-600 hover:bg-green-700 text-white px-5 py-2 rounded-lg transition duration-200 shadow">
                  Get Started
                </Link>
              </>
            )}
          </div>

          {/* Hamburger */}
          <button onClick={() => setMenuOpen(!menuOpen)} className="md:hidden text-white text-3xl focus:outline-none">
            {menuOpen ? "✕" : "☰"}
          </button>
        </div>

        {/* Mobile Menu */}
        <div className={`md:hidden transition-all duration-300 overflow-hidden ${menuOpen ? "max-h-96 py-4" : "max-h-0"}`}>
          <div className="flex flex-col gap-4 border-t border-gray-800 pt-4">
            <Link to="/" onClick={closeMenu} className="text-gray-300 hover:text-green-400">Home</Link>
            <Link to="/features" onClick={closeMenu} className="text-gray-300 hover:text-green-400">Features</Link>
            <Link to="/about" onClick={closeMenu} className="text-gray-300 hover:text-green-400">About</Link>

            {isLoggedIn ? (
              <>
                <span className="text-gray-400 text-sm">👤 {user?.name}</span>
                <Link to="/chat" onClick={closeMenu} className="bg-green-600 text-white px-4 py-2 rounded-lg text-center">
                  Start Debate
                </Link>
                <button onClick={handleLogout} className="text-red-400 text-left hover:text-red-300">
                  Logout
                </button>
              </>
            ) : (
              <>
                <Link to="/login" onClick={closeMenu} className="text-gray-300 hover:text-green-400">Sign In</Link>
                <Link to="/register" onClick={closeMenu} className="bg-green-600 text-white px-4 py-2 rounded-lg text-center">
                  Get Started
                </Link>
              </>
            )}
          </div>
        </div>
      </div>
    </nav>
  );
}
