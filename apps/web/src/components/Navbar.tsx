import { ShieldCheck } from 'lucide-react';
import { Link } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { useAuth } from '../context/AuthContext';
import { LanguageSelector } from './LanguageSelector';
import { ThemeToggle } from './ThemeToggle';

export function Navbar() {
  const { t } = useTranslation();
  const { user } = useAuth();

  return (
    <header className="sticky top-0 z-40 border-b border-slate-200/80 dark:border-slate-800 bg-white/90 dark:bg-slate-950/90 backdrop-blur">
      <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-3 sm:px-6 lg:px-8">
        <Link to="/" className="flex items-center gap-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-navy-900 dark:bg-royal-600 text-white shadow-sm">
            <ShieldCheck className="h-5 w-5" />
          </div>
          <div>
            <span className="text-lg font-extrabold tracking-tight text-navy-900 dark:text-white">EDUVAULT</span>
            <span className="hidden sm:block text-[10px] font-medium uppercase tracking-widest text-slate-500 dark:text-slate-400">
              {t('brandTag')}
            </span>
          </div>
        </Link>

        <nav className="hidden md:flex items-center gap-6 text-sm font-medium text-slate-600 dark:text-slate-300">
          <Link to="/" className="hover:text-royal-600 dark:hover:text-royal-400 transition">
            {t('navHome')}
          </Link>
          <a href="/#how-it-works" className="hover:text-royal-600 dark:hover:text-royal-400 transition">
            {t('navHowItWorks')}
          </a>
          <a href="/#pricing" className="hover:text-royal-600 dark:hover:text-royal-400 transition">
            {t('navPricing')}
          </a>
          <Link to="/verify" className="hover:text-royal-600 dark:hover:text-royal-400 transition">
            {t('navVerify')}
          </Link>
        </nav>

        <div className="flex items-center gap-2.5">
          <LanguageSelector />
          <ThemeToggle />
          {user ? (
            <Link to="/dashboard" className="btn-primary">
              {t('navDashboard')}
            </Link>
          ) : (
            <div className="flex items-center gap-2">
              <Link to="/login" className="btn-secondary">
                {t('navSignIn')}
              </Link>
              <Link to="/register" className="btn-primary hidden sm:inline-flex">
                {t('navGetStarted')}
              </Link>
            </div>
          )}
        </div>
      </div>
    </header>
  );
}
