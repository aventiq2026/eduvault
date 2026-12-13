import { Monitor, Moon, Sun } from 'lucide-react';
import { ThemeMode, useTheme } from '../context/ThemeContext';
import { apiRequest, getAccessToken } from '../lib/api';

export function ThemeToggle() {
  const { theme, setTheme } = useTheme();

  const handleSelect = (mode: ThemeMode) => {
    setTheme(mode);
    if (getAccessToken()) {
      apiRequest('/auth/me', { method: 'PATCH', body: JSON.stringify({ preferred_theme: mode }) }).catch(() => {});
    }
  };

  const options: { mode: ThemeMode; icon: typeof Sun; label: string }[] = [
    { mode: 'light', icon: Sun, label: 'Light' },
    { mode: 'dark', icon: Moon, label: 'Dark' },
    { mode: 'system', icon: Monitor, label: 'System' },
  ];

  return (
    <div
      className="inline-flex items-center rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-100/80 dark:bg-slate-800/80 p-0.5"
      role="group"
      aria-label="Theme selector"
    >
      {options.map(({ mode, icon: Icon, label }) => (
        <button
          key={mode}
          type="button"
          onClick={() => handleSelect(mode)}
          title={`${label} theme`}
          className={`flex items-center gap-1 rounded-md px-2 py-1 text-xs font-medium transition ${
            theme === mode
              ? 'bg-white dark:bg-slate-900 text-royal-600 dark:text-royal-500 shadow-sm'
              : 'text-slate-500 dark:text-slate-400 hover:text-slate-900 dark:hover:text-slate-100'
          }`}
        >
          <Icon className="h-3.5 w-3.5" />
          <span className="hidden sm:inline">{label}</span>
        </button>
      ))}
    </div>
  );
}
