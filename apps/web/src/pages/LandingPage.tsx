import { useQuery } from '@tanstack/react-query';
import {
  ArrowRight,
  Award,
  Building2,
  CheckCircle2,
  FileCheck2,
  Globe2,
  GraduationCap,
  Lock,
  QrCode,
  ShieldCheck,
  Users,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { Navbar } from '../components/Navbar';
import { apiRequest } from '../lib/api';

export function LandingPage() {
  const { t } = useTranslation();
  const { data: plans = [] } = useQuery<any[]>({
    queryKey: ['public-plans'],
    queryFn: () => apiRequest('/billing/plans'),
    retry: false,
  });

  const pillars = [
    { icon: Building2, title: t('pillar1Title'), desc: t('pillar1Desc') },
    { icon: GraduationCap, title: t('pillar2Title'), desc: t('pillar2Desc') },
    { icon: Users, title: t('pillar3Title'), desc: t('pillar3Desc') },
    { icon: FileCheck2, title: t('pillar4Title'), desc: t('pillar4Desc') },
  ];

  const steps = [
    { num: '01', title: t('step1Title'), desc: t('step1Desc') },
    { num: '02', title: t('step2Title'), desc: t('step2Desc') },
    { num: '03', title: t('step3Title'), desc: t('step3Desc') },
    { num: '04', title: t('step4Title'), desc: t('step4Desc') },
  ];

  return (
    <div className="min-h-screen flex flex-col">
      <Navbar />

      {/* Hero */}
      <section className="relative overflow-hidden bg-gradient-to-b from-slate-900 via-navy-900 to-slate-950 text-white">
        <div className="absolute inset-0 bg-[radial-gradient(circle_at_top_right,rgba(37,99,235,0.28),transparent_55%)]" />
        <div className="relative mx-auto max-w-7xl px-4 py-20 sm:px-6 lg:px-8 lg:py-28">
          <div className="max-w-3xl">
            <div className="inline-flex items-center gap-2 rounded-full border border-blue-400/30 bg-blue-500/10 px-3.5 py-1 text-xs font-semibold text-blue-200 mb-6">
              <Globe2 className="h-3.5 w-3.5" /> {t('heroBadge')}
            </div>
            <h1 className="text-4xl font-extrabold tracking-tight sm:text-5xl lg:text-6xl leading-[1.1]">
              {t('heroHeadline')}
            </h1>
            <p className="mt-6 text-lg text-slate-300 leading-relaxed">{t('heroSub')}</p>

            <div className="mt-9 flex flex-wrap gap-3.5">
              <Link
                to="/register?role=institution_admin"
                className="inline-flex items-center gap-2 rounded-lg bg-royal-600 px-5 py-3 text-sm font-semibold text-white shadow-lg shadow-royal-600/30 hover:bg-royal-500 transition"
              >
                {t('ctaInstitution')} <ArrowRight className="h-4 w-4" />
              </Link>
              <Link
                to="/login"
                className="inline-flex items-center gap-2 rounded-lg border border-slate-600 bg-slate-800/70 px-5 py-3 text-sm font-semibold text-white hover:bg-slate-800 transition"
              >
                {t('ctaStudent')}
              </Link>
              <Link
                to="/verify"
                className="inline-flex items-center gap-2 rounded-lg border border-blue-400/40 bg-blue-500/10 px-5 py-3 text-sm font-semibold text-blue-100 hover:bg-blue-500/20 transition"
              >
                <QrCode className="h-4 w-4" /> {t('ctaVerify')}
              </Link>
            </div>
          </div>

          <div className="mt-14 grid grid-cols-1 gap-4 sm:grid-cols-3 border-t border-slate-800 pt-8 text-sm">
            <div className="flex items-center gap-3 text-slate-300">
              <ShieldCheck className="h-5 w-5 text-emerald-400 shrink-0" />
              <span>{t('trustSig')}</span>
            </div>
            <div className="flex items-center gap-3 text-slate-300">
              <Lock className="h-5 w-5 text-blue-400 shrink-0" />
              <span>{t('trustTenant')}</span>
            </div>
            <div className="flex items-center gap-3 text-slate-300">
              <Award className="h-5 w-5 text-amber-400 shrink-0" />
              <span>{t('trustGrading')}</span>
            </div>
          </div>
        </div>
      </section>

      {/* Stakeholder Pillars */}
      <section className="mx-auto max-w-7xl px-4 py-20 sm:px-6 lg:px-8">
        <div className="text-center max-w-2xl mx-auto">
          <h2 className="text-3xl font-bold tracking-tight text-slate-900 dark:text-white">
            {t('pillarsHeading')}
          </h2>
          <p className="mt-3 text-slate-600 dark:text-slate-400">
            {t('pillarsSub')}
          </p>
        </div>

        <div className="mt-12 grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
          {pillars.map(({ icon: Icon, title, desc }) => (
            <div key={title} className="card p-6 hover:border-royal-500/50 transition">
              <div className="flex h-11 w-11 items-center justify-center rounded-lg bg-royal-600/10 text-royal-600 dark:text-royal-400 mb-4">
                <Icon className="h-5 w-5" />
              </div>
              <h3 className="text-base font-bold text-slate-900 dark:text-white">{title}</h3>
              <p className="mt-2 text-sm text-slate-600 dark:text-slate-400 leading-relaxed">{desc}</p>
            </div>
          ))}
        </div>
      </section>

      {/* How It Works */}
      <section id="how-it-works" className="bg-slate-100/70 dark:bg-slate-900/50 border-y border-slate-200 dark:border-slate-800 py-20">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="max-w-2xl">
            <h2 className="text-3xl font-bold tracking-tight text-slate-900 dark:text-white">{t('howHeading')}</h2>
            <p className="mt-3 text-slate-600 dark:text-slate-400">
              {t('howSub')}
            </p>
          </div>
          <div className="mt-12 grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
            {steps.map((s) => (
              <div key={s.num} className="card p-6">
                <span className="text-xs font-extrabold tracking-widest text-royal-600 dark:text-royal-400">
                  {t('stepLabel')} {s.num}
                </span>
                <h3 className="mt-2 text-base font-bold text-slate-900 dark:text-white">{s.title}</h3>
                <p className="mt-2 text-sm text-slate-600 dark:text-slate-400 leading-relaxed">{s.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Pricing */}
      <section id="pricing" className="mx-auto max-w-7xl px-4 py-20 sm:px-6 lg:px-8">
        <div className="text-center max-w-2xl mx-auto">
          <h2 className="text-3xl font-bold tracking-tight text-slate-900 dark:text-white">
            {t('pricingHeading')}
          </h2>
          <p className="mt-3 text-slate-600 dark:text-slate-400">
            {t('pricingSub')}
          </p>
        </div>

        <div className="mt-12 grid gap-6 md:grid-cols-3">
          {(plans.length > 0
            ? plans.filter((p) => p.target_type === 'institution').slice(0, 3)
            : [
                { code: 'starter', name: 'Starter', price_amount: 99, currency: 'USD', billing_interval: 'monthly', features: ['Up to 500 students', 'Result processing & approvals', 'Student portal access'] },
                { code: 'pro', name: 'Professional', price_amount: 299, currency: 'USD', billing_interval: 'monthly', features: ['Up to 5,000 students', 'Signed PDF transcripts & QR codes', 'Parent portal & analytics'] },
                { code: 'enterprise', name: 'Enterprise', price_amount: 4990, currency: 'USD', billing_interval: 'yearly', features: ['Unlimited students', 'White-label branding', 'Bulk migration & API integrations'] },
              ]
          ).map((plan) => (
            <div key={plan.code} className="card p-7 flex flex-col justify-between">
              <div>
                <h3 className="text-lg font-bold text-slate-900 dark:text-white">{plan.name}</h3>
                <div className="mt-4 flex items-baseline gap-1">
                  <span className="text-3xl font-extrabold text-slate-900 dark:text-white">
                    {plan.currency} {plan.price_amount}
                  </span>
                  <span className="text-sm text-slate-500">/{plan.billing_interval}</span>
                </div>
                <ul className="mt-6 space-y-2.5 text-sm text-slate-600 dark:text-slate-300">
                  {(plan.features || []).map((f: string) => (
                    <li key={f} className="flex items-start gap-2">
                      <CheckCircle2 className="h-4 w-4 text-emerald-500 mt-0.5 shrink-0" />
                      <span>{f}</span>
                    </li>
                  ))}
                </ul>
              </div>
              <Link to="/register?role=institution_admin" className="btn-primary mt-8 w-full">
                {t('navGetStarted')}
              </Link>
            </div>
          ))}
        </div>
      </section>

      {/* Footer */}
      <footer className="mt-auto border-t border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-950 py-10">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8 flex flex-col sm:flex-row items-center justify-between gap-4 text-sm text-slate-500 dark:text-slate-400">
          <div className="flex items-center gap-2 font-semibold text-slate-900 dark:text-white">
            <img src="/favicon.png" alt="EduRec" className="h-4 w-4 rounded object-cover" /> EduRec Global Academic Records Platform
          </div>
          <div className="flex flex-wrap gap-5">
            <Link to="/about" className="hover:text-royal-600">About</Link>
            <Link to="/solutions" className="hover:text-royal-600">Solutions</Link>
            <Link to="/security" className="hover:text-royal-600">Security & Trust</Link>
            <Link to="/faq" className="hover:text-royal-600">FAQ & Contact</Link>
            <Link to="/verify" className="hover:text-royal-600">Verify Credential</Link>
            <Link to="/privacy" className="hover:text-royal-600">Privacy Policy</Link>
            <Link to="/terms" className="hover:text-royal-600">Terms</Link>
          </div>
        </div>
      </footer>
    </div>
  );
}
