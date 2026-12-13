import { useEffect, useRef, useState } from 'react';
import { Check, ChevronDown, Globe } from 'lucide-react';
import { useTranslation } from 'react-i18next';
import { setAppLanguage, SUPPORTED_LANGUAGES } from '../lib/i18n';

export function LanguageSelector() {
  const { i18n } = useTranslation();
  const [open, setOpen] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);

  const currentCode = (i18n.language || 'en').split('-')[0].toLowerCase();
  const activeLang = SUPPORTED_LANGUAGES.find((l) => l.code === currentCode) || SUPPORTED_LANGUAGES[0];

  useEffect(() => {
    const onOutsideClick = (e: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    };
    document.addEventListener('mousedown', onOutsideClick);
    return () => document.removeEventListener('mousedown', onOutsideClick);
  }, []);

  return (
    <div ref={containerRef} className="relative">
      <button
        type="button"
        aria-label="Select Language"
        aria-expanded={open}
        onClick={() => setOpen((v) => !v)}
        className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 px-2.5 py-1.5 text-xs font-semibold text-slate-700 dark:text-slate-200 hover:border-royal-500/60 transition"
      >
        <Globe className="h-3.5 w-3.5 text-royal-600 dark:text-royal-400" />
        <span className="hidden sm:inline">{activeLang.label}</span>
        <span className="sm:hidden uppercase">{activeLang.code}</span>
        <ChevronDown className={`h-3.5 w-3.5 text-slate-400 transition-transform ${open ? 'rotate-180' : ''}`} />
      </button>

      {open && (
        <div
          role="listbox"
          className="absolute right-0 z-50 mt-1.5 w-48 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 p-1.5 shadow-xl"
        >
          {SUPPORTED_LANGUAGES.map((lang) => {
            const isSelected = lang.code === activeLang.code;
            return (
              <button
                key={lang.code}
                type="button"
                role="option"
                aria-selected={isSelected}
                onClick={() => {
                  setAppLanguage(lang.code);
                  setOpen(false);
                }}
                className={`flex w-full items-center justify-between rounded-lg px-2.5 py-2 text-xs transition ${
                  isSelected
                    ? 'bg-royal-600/10 text-royal-700 dark:bg-royal-500/20 dark:text-royal-300 font-bold'
                    : 'text-slate-700 dark:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-800'
                }`}
              >
                <div className="flex items-center gap-2">
                  <span className="inline-block w-6 rounded bg-slate-100 dark:bg-slate-800 px-1 py-0.5 text-center font-mono text-[10px] uppercase text-slate-500 dark:text-slate-400">
                    {lang.code}
                  </span>
                  <span>{lang.label}</span>
                </div>
                {isSelected && <Check className="h-3.5 w-3.5 text-royal-600 dark:text-royal-400" />}
              </button>
            );
          })}
        </div>
      )}
    </div>
  );
}
