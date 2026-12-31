import React, { useEffect, useState } from 'react';
import { Building2, CheckCircle2, KeyRound, MailCheck, ShieldCheck } from 'lucide-react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { z } from 'zod';
import { Navbar } from '../components/Navbar';
import { PasswordInput } from '../components/PasswordInput';
import { SearchableSelect } from '../components/SearchableSelect';
import { useAuth } from '../context/AuthContext';
import { apiRequest } from '../lib/api';
import { CATEGORY_STRUCTURE_DEFAULTS, formatHierarchyChain } from '../lib/institutionStructure';
import { getCountryByName, WORLD_COUNTRIES } from '../lib/worldLocations';

const loginSchema = z.object({
  email: z.string().min(2, 'Please enter your email address or student matriculation ID.'),
  password: z.string().min(1, 'Password is required.'),
  mfaCode: z.string().optional(),
});

const registerSchema = z.object({
  fullName: z.string().min(2, 'Full name must be at least 2 characters.'),
  email: z.string().email('Please enter a valid email address.'),
  password: z.string().min(8, 'Password must be at least 8 characters.'),
  role: z.enum(['student', 'parent', 'institution_admin', 'employer', 'verifying_org']),
});

export function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [mfaCode, setMfaCode] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    const parsed = loginSchema.safeParse({ email, password, mfaCode });
    if (!parsed.success) {
      setError(parsed.error.issues[0].message);
      return;
    }
    setLoading(true);
    try {
      await login(email, password, mfaCode || undefined);
      navigate('/dashboard');
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex flex-col">
      <Navbar />
      <main className="flex-1 flex items-center justify-center px-4 py-12">
        <div className="card w-full max-w-md p-7">
          <div className="flex items-center gap-2 text-royal-600 dark:text-royal-400 font-bold text-sm mb-2">
            <ShieldCheck className="h-5 w-5" /> Secure Sign In
          </div>
          <h1 className="text-2xl font-extrabold text-slate-900 dark:text-white">Welcome back to EDUVAULT</h1>
          <p className="mt-1 text-sm text-slate-500">Access your institutional, student, parent, or verification portal.</p>

          <form onSubmit={handleSubmit} className="mt-6 space-y-4">
            <div>
              <label className="block text-xs font-semibold uppercase text-slate-500 mb-1">
                Email Address or Student Matric / ID No.
              </label>
              <input
                type="text"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="input"
                placeholder="you@institution.edu or MIU/2023/00412"
              />
            </div>
            <div>
              <div className="flex items-center justify-between mb-1">
                <label className="block text-xs font-semibold uppercase text-slate-500">Password</label>
                <Link to="/forgot-password" className="text-xs font-semibold text-royal-600 hover:underline">
                  Forgot password?
                </Link>
              </div>
              <PasswordInput required value={password} onChange={(e) => setPassword(e.target.value)} placeholder="••••••••" />
            </div>
            <div>
              <label className="block text-xs font-semibold uppercase text-slate-500 mb-1">2FA Code (if enabled)</label>
              <input type="text" value={mfaCode} onChange={(e) => setMfaCode(e.target.value)} className="input font-mono" placeholder="Optional 6-digit TOTP" />
            </div>

            {error && <p className="text-sm text-rose-600 dark:text-rose-400">{error}</p>}

            <button type="submit" disabled={loading} className="btn-primary w-full py-2.5">
              {loading ? 'Signing in...' : 'Sign In'}
            </button>
          </form>

          <div className="mt-6 pt-5 border-t border-slate-200 dark:border-slate-800">
            <p className="text-[11px] font-bold uppercase tracking-wider text-slate-400 mb-2.5">
              Demo Accounts (Ordered by Institutional Hierarchy)
            </p>
            <div className="grid grid-cols-2 gap-1.5 text-xs">
              {[
                { label: '1. University Admin', email: 'admin@meridian.edu', pass: 'Institution123!' },
                { label: '2. Exam Officer (Uni)', email: 'examofficer@meridian.edu', pass: 'ExamOfficer123!' },
                { label: '3. Lecturer (Uni)', email: 'lecturer@meridian.edu', pass: 'Lecturer123!' },
                { label: '4. Student (Uni)', email: 'student@meridian.edu', pass: 'Student123!' },
                { label: 'School Principal', email: 'principal@royalcrest.edu', pass: 'Principal123!' },
                { label: 'Exam Officer (School)', email: 'exams@royalcrest.edu', pass: 'ExamOfficer123!' },
                { label: 'Parent / Guardian', email: 'parent@eduvault.org', pass: 'Parent123!' },
                { label: 'Platform Super Admin', email: 'superadmin@eduvault.org', pass: 'SuperAdmin123!' },
              ].map((acc) => (
                <button
                  key={acc.email}
                  type="button"
                  onClick={() => {
                    setEmail(acc.email);
                    setPassword(acc.pass);
                    setError('');
                  }}
                  className="rounded-lg border border-slate-200 dark:border-slate-800 px-2.5 py-1.5 text-left hover:border-royal-500/60 hover:bg-royal-500/5 transition"
                >
                  <p className="font-bold text-slate-800 dark:text-slate-200 truncate">{acc.label}</p>
                  <p className="font-mono text-[10px] text-slate-400 truncate">{acc.email}</p>
                </button>
              ))}
            </div>
          </div>

          <p className="mt-5 text-center text-sm text-slate-500">
            New to EDUVAULT?{' '}
            <Link to="/register" className="font-semibold text-royal-600 hover:underline">
              Create an account
            </Link>
          </p>
        </div>
      </main>
    </div>
  );
}

const ROLE_OPTIONS = [
  {
    value: 'student',
    label: 'Student / Graduate (Access & share your records)',
    description: 'For students and alumni to view results, download official transcripts, and share verified links.',
  },
  {
    value: 'parent',
    label: 'Parent / Guardian / Sponsor (Monitor a ward)',
    description: 'For parents or sponsors linked to a student to view authorized academic progress and results.',
  },
  {
    value: 'institution_admin',
    label: 'Educational Institution Admin (Issue & manage records)',
    description: 'For schools, colleges, and universities onboarding their institution to publish results and issue credentials.',
  },
  {
    value: 'employer',
    label: 'Employer / Recruiter (Hire & verify candidates)',
    description: 'For companies and HR teams verifying job applicants’ degrees, certificates, and transcripts.',
  },
  {
    value: 'verifying_org',
    label: 'Admissions & Verification Agency (Verify applicant records)',
    description: 'For admissions offices, embassies, licensing boards, and evaluation agencies verifying transcripts submitted by applicants.',
  },
] as const;

export function RegisterPage() {
  const { register } = useAuth();
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const [role, setRole] = useState<any>(params.get('role') || 'student');
  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [country, setCountry] = useState('United Kingdom');
  const [phoneCodeIso, setPhoneCodeIso] = useState('GB');
  const [phoneLocal, setPhoneLocal] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  const countryOptions = WORLD_COUNTRIES.map((c) => ({
    value: c.name,
    label: c.name,
    sublabel: `${c.code} • ${c.currency}`,
    searchTerms: `${c.code} ${c.dialCode}`,
  }));

  const dialCodeOptions = WORLD_COUNTRIES.map((c) => ({
    value: c.code,
    label: `${c.dialCode} (${c.code})`,
    sublabel: c.name,
    searchTerms: `${c.name} ${c.code} ${c.dialCode}`,
  }));

  const selectedDialCountry = WORLD_COUNTRIES.find((c) => c.code === phoneCodeIso) || getCountryByName(country);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    const parsed = registerSchema.safeParse({ fullName, email, password, role });
    if (!parsed.success) {
      setError(parsed.error.issues[0].message);
      return;
    }
    setLoading(true);
    try {
      const fullPhone = phoneLocal.trim() ? `${selectedDialCountry.dialCode} ${phoneLocal.trim()}` : undefined;
      const user = await register({ email, password, full_name: fullName, role, country, phone: fullPhone });
      if (user.role === 'institution_admin') {
        navigate('/institution-onboarding');
      } else {
        navigate('/dashboard');
      }
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex flex-col">
      <Navbar />
      <main className="flex-1 flex items-center justify-center px-4 py-12">
        <div className="card w-full max-w-md p-7">
          <h1 className="text-2xl font-extrabold text-slate-900 dark:text-white">Create Your EDUVAULT Account</h1>
          <p className="mt-1 text-sm text-slate-500">Choose your role to get started immediately.</p>

          <form onSubmit={handleSubmit} className="mt-6 space-y-4">
            <div>
              <label className="block text-xs font-semibold uppercase text-slate-500 mb-1">Account Category</label>
              <select value={role} onChange={(e) => setRole(e.target.value)} className="input">
                {ROLE_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>
              <p className="mt-1.5 rounded-lg bg-slate-100 dark:bg-slate-800/70 px-3 py-2 text-xs text-slate-600 dark:text-slate-300">
                {(ROLE_OPTIONS.find((opt) => opt.value === role) ?? ROLE_OPTIONS[0]).description}
              </p>
            </div>
            <div>
              <label className="block text-xs font-semibold uppercase text-slate-500 mb-1">Full Name</label>
              <input type="text" required value={fullName} onChange={(e) => setFullName(e.target.value)} className="input" placeholder="Dr. Jane Doe" />
            </div>
            <div>
              <label className="block text-xs font-semibold uppercase text-slate-500 mb-1">Email Address</label>
              <input type="email" required value={email} onChange={(e) => setEmail(e.target.value)} className="input" placeholder="jane@institution.edu" />
            </div>
            <div>
              <label className="block text-xs font-semibold uppercase text-slate-500 mb-1">Country / Jurisdiction</label>
              <SearchableSelect
                ariaLabel="Country or Jurisdiction"
                options={countryOptions}
                value={country}
                placeholder="Select country..."
                searchPlaceholder="Search all countries..."
                onChange={(nextCountry) => {
                  setCountry(nextCountry);
                  setPhoneCodeIso(getCountryByName(nextCountry).code);
                }}
              />
            </div>
            <div>
              <label className="block text-xs font-semibold uppercase text-slate-500 mb-1">Phone Number (Optional)</label>
              <div className="grid grid-cols-1 sm:grid-cols-12 gap-2">
                <div className="sm:col-span-5">
                  <SearchableSelect
                    ariaLabel="International Phone Code"
                    options={dialCodeOptions}
                    value={phoneCodeIso}
                    placeholder="+44"
                    searchPlaceholder="Search country or +code..."
                    onChange={(iso) => setPhoneCodeIso(iso)}
                  />
                </div>
                <div className="sm:col-span-7">
                  <input
                    type="tel"
                    value={phoneLocal}
                    onChange={(e) => setPhoneLocal(e.target.value)}
                    className="input"
                    placeholder="Phone number"
                  />
                </div>
              </div>
            </div>
            <div>
              <label className="block text-xs font-semibold uppercase text-slate-500 mb-1">Password (min 8 chars)</label>
              <PasswordInput required minLength={8} value={password} onChange={(e) => setPassword(e.target.value)} placeholder="Create a strong password" />
            </div>

            {error && <p className="text-sm text-rose-600 dark:text-rose-400">{error}</p>}

            <button type="submit" disabled={loading} className="btn-primary w-full py-2.5">
              {loading ? 'Creating account...' : 'Continue'}
            </button>
          </form>

          <p className="mt-5 text-center text-sm text-slate-500">
            Already have an account?{' '}
            <Link to="/login" className="font-semibold text-royal-600 hover:underline">
              Sign in
            </Link>
          </p>
        </div>
      </main>
    </div>
  );
}

export function ForgotPasswordPage() {
  const [email, setEmail] = useState('');
  const [message, setMessage] = useState('');
  const [devToken, setDevToken] = useState('');
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    try {
      const res = await apiRequest('/auth/password-reset/request', {
        method: 'POST',
        body: JSON.stringify({ email }),
      });
      setMessage(res.status);
      if (res.dev_reset_token) setDevToken(res.dev_reset_token);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex flex-col">
      <Navbar />
      <main className="flex-1 flex items-center justify-center px-4 py-12">
        <div className="card w-full max-w-md p-7 space-y-4">
          <div className="flex items-center gap-2 text-royal-600 font-bold text-sm">
            <KeyRound className="h-5 w-5" /> Account Recovery
          </div>
          <h1 className="text-2xl font-extrabold">Reset Your Password</h1>
          <p className="text-sm text-slate-500">Enter your registered email address to receive a time-limited reset link.</p>
          <form onSubmit={handleSubmit} className="space-y-4">
            <input type="email" required className="input" placeholder="you@institution.edu" value={email} onChange={(e) => setEmail(e.target.value)} />
            <button type="submit" disabled={loading} className="btn-primary w-full">
              {loading ? 'Sending...' : 'Send Reset Link'}
            </button>
          </form>
          {message && <p className="text-xs text-emerald-600 font-medium">{message}</p>}
          {devToken && (
            <div className="rounded-lg bg-slate-100 dark:bg-slate-800 p-3 text-xs">
              <p className="font-semibold mb-1">Dev Mode Reset Link:</p>
              <Link to={`/reset-password?token=${encodeURIComponent(devToken)}`} className="text-royal-600 underline break-all">
                Continue to Reset Password
              </Link>
            </div>
          )}
        </div>
      </main>
    </div>
  );
}

export function ResetPasswordPage() {
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const [token, setToken] = useState(params.get('token') || '');
  const [newPassword, setNewPassword] = useState('');
  const [error, setError] = useState('');
  const [done, setDone] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    if (newPassword.length < 8) {
      setError('Password must be at least 8 characters.');
      return;
    }
    try {
      await apiRequest('/auth/password-reset/confirm', {
        method: 'POST',
        body: JSON.stringify({ token, new_password: newPassword }),
      });
      setDone(true);
      setTimeout(() => navigate('/login'), 2000);
    } catch (err: any) {
      setError(err.message);
    }
  };

  return (
    <div className="min-h-screen flex flex-col">
      <Navbar />
      <main className="flex-1 flex items-center justify-center px-4 py-12">
        <div className="card w-full max-w-md p-7 space-y-4">
          <h1 className="text-2xl font-extrabold">Set New Password</h1>
          {done ? (
            <div className="flex items-center gap-2 text-emerald-600 font-semibold text-sm">
              <CheckCircle2 className="h-5 w-5" /> Password updated! Redirecting to Sign In...
            </div>
          ) : (
            <form onSubmit={handleSubmit} className="space-y-4">
              <input required className="input font-mono text-xs" placeholder="Reset Token" value={token} onChange={(e) => setToken(e.target.value)} />
              <PasswordInput required minLength={8} placeholder="New strong password (min 8 chars)" value={newPassword} onChange={(e) => setNewPassword(e.target.value)} />
              {error && <p className="text-xs text-rose-600">{error}</p>}
              <button type="submit" className="btn-primary w-full">Update Password</button>
            </form>
          )}
        </div>
      </main>
    </div>
  );
}

export function VerifyEmailPage() {
  const [params] = useSearchParams();
  const token = params.get('token') || '';
  const [status, setStatus] = useState<'verifying' | 'ok' | 'err'>(token ? 'verifying' : 'err');
  const [msg, setMsg] = useState('');

  useEffect(() => {
    if (!token) {
      setMsg('Missing verification token.');
      return;
    }
    apiRequest('/auth/email-verification/confirm', {
      method: 'POST',
      body: JSON.stringify({ token }),
    })
      .then(() => setStatus('ok'))
      .catch((e) => {
        setStatus('err');
        setMsg(e.message);
      });
  }, [token]);

  return (
    <div className="min-h-screen flex flex-col">
      <Navbar />
      <main className="flex-1 flex items-center justify-center px-4 py-12">
        <div className="card w-full max-w-md p-7 text-center space-y-4">
          <MailCheck className="h-10 w-10 text-royal-600 mx-auto" />
          <h1 className="text-xl font-extrabold">Email Verification</h1>
          {status === 'verifying' && <p className="text-sm text-slate-500">Confirming your email address...</p>}
          {status === 'ok' && <p className="text-sm text-emerald-600 font-semibold">Your email address is verified!</p>}
          {status === 'err' && <p className="text-sm text-rose-600">{msg}</p>}
          <Link to="/dashboard" className="btn-primary">Continue to Dashboard</Link>
        </div>
      </main>
    </div>
  );
}

export function InstitutionOnboardingPage() {
  const { refreshUser } = useAuth();
  const navigate = useNavigate();
  const [step, setStep] = useState<1 | 2 | 3>(1);
  const [form, setForm] = useState({
    name: '',
    category: 'University',
    country: 'United Kingdom',
    state_region: getCountryByName('United Kingdom').states[0] || 'Greater London (England)',
    city: '',
    address: '',
    website: '',
    official_email: '',
    phone: '',
    accreditation_number: '',
    primary_color: '#0F172A',
    accent_color: '#2563EB',
    rep_name: '',
    rep_designation: 'Registrar',
  });
  const [phoneCodeIso, setPhoneCodeIso] = useState('GB');
  const [phoneLocal, setPhoneLocal] = useState('');
  const selectedCountryMeta = getCountryByName(form.country);
  const selectedDialCountry = WORLD_COUNTRIES.find((c) => c.code === phoneCodeIso) || selectedCountryMeta;

  const countryOptions = WORLD_COUNTRIES.map((c) => ({
    value: c.name,
    label: c.name,
    badge: c.code,
    searchTerms: `${c.code} ${c.dialCode}`,
  }));

  const stateOptions = selectedCountryMeta.states.map((st) => ({
    value: st,
    label: st,
  }));

  const dialCodeOptions = WORLD_COUNTRIES.map((c) => ({
    value: c.code,
    badge: c.code,
    triggerLabel: c.dialCode,
    label: `${c.name} (${c.dialCode})`,
    searchTerms: `${c.name} ${c.code} ${c.dialCode}`,
  }));

  const composedPhone = phoneLocal.trim()
    ? `${selectedDialCountry.dialCode} ${phoneLocal.trim().replace(/^\+\d[\d-]*\s*/, '')}`
    : '';
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  const nextStep = () => {
    setError('');
    if (step === 1 && !form.name.trim()) {
      setError('Institution name is required.');
      return;
    }
    if (step === 2 && (!form.country.trim() || !form.state_region.trim() || !form.city.trim() || !form.official_email.trim() || !phoneLocal.trim())) {
      setError('Country, state/region/province, city, official email, and telephone number are required.');
      return;
    }
    setStep((s) => (s === 1 ? 2 : 3));
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError('');
    try {
      await apiRequest('/institutions', {
        method: 'POST',
        body: JSON.stringify({ ...form, phone: composedPhone || form.phone }),
      });
      await refreshUser();
      navigate('/dashboard');
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex flex-col">
      <Navbar />
      <main className="mx-auto max-w-3xl w-full px-4 py-10">
        <div className="card p-7">
          <div className="flex items-center justify-between mb-4">
            <div className="flex items-center gap-2 text-royal-600 font-bold text-sm">
              <Building2 className="h-5 w-5" /> Guided Institutional Onboarding Wizard
            </div>
            <span className="text-xs font-bold text-slate-500">Step {step} of 3</span>
          </div>

          <div className="grid grid-cols-3 gap-2 mb-6">
            {[1, 2, 3].map((n) => (
              <div key={n} className={`h-1.5 rounded-full ${step >= n ? 'bg-royal-600' : 'bg-slate-200 dark:bg-slate-800'}`} />
            ))}
          </div>

          <h1 className="text-2xl font-extrabold text-slate-900 dark:text-white">
            {step === 1 && 'Institution Identity & Category'}
            {step === 2 && 'Location & Official Contact'}
            {step === 3 && 'Accreditation, Representative & Branding'}
          </h1>

          <form onSubmit={handleSubmit} className="mt-6 space-y-4">
            {step === 1 && (
              <div className="grid sm:grid-cols-2 gap-4">
                <div className="sm:col-span-2">
                  <label className="block text-xs font-semibold uppercase text-slate-500 mb-1">Institution Name</label>
                  <input required className="input" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="Meridian International University" />
                </div>
                <div className="sm:col-span-2">
                  <label className="block text-xs font-semibold uppercase text-slate-500 mb-1">Institution Category</label>
                  <select className="input" value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })}>
                    <option>University</option>
                    <option>College</option>
                    <option>Polytechnic</option>
                    <option>Secondary School</option>
                    <option>Technical and Vocational Institution</option>
                    <option>Professional Training Institution</option>
                    <option>Other</option>
                  </select>
                </div>
                <div className="sm:col-span-2 rounded-xl border border-royal-500/25 bg-royal-500/5 p-4">
                  <p className="text-xs font-bold uppercase tracking-wider text-royal-700 dark:text-royal-300">
                    Default Administrative Record Hierarchy ({form.category})
                  </p>
                  <p className="mt-1.5 text-xs text-slate-600 dark:text-slate-300">
                    {formatHierarchyChain(CATEGORY_STRUCTURE_DEFAULTS[form.category] || CATEGORY_STRUCTURE_DEFAULTS.Other).join(' → ')}
                  </p>
                  <p className="mt-1 text-[11px] text-slate-500">
                    You can further customize division names, streams, levels/classes, and calendar terms inside your Institution Portal after onboarding.
                  </p>
                </div>
              </div>
            )}

            {step === 2 && (
              <div className="grid sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-semibold uppercase text-slate-500 mb-1">Country</label>
                  <SearchableSelect
                    ariaLabel="Country"
                    options={countryOptions}
                    value={form.country}
                    placeholder="Select country..."
                    searchPlaceholder="Search country or code..."
                    onChange={(nextCountry) => {
                      const meta = getCountryByName(nextCountry);
                      setForm({
                        ...form,
                        country: nextCountry,
                        state_region: meta.states[0] || '',
                      });
                      setPhoneCodeIso(meta.code);
                    }}
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold uppercase text-slate-500 mb-1">State / Region / Province</label>
                  <SearchableSelect
                    ariaLabel="State, Region, or Province"
                    options={stateOptions}
                    value={form.state_region}
                    placeholder="Select state or province..."
                    searchPlaceholder={`Search ${form.country} states/regions...`}
                    onChange={(nextState) => setForm({ ...form, state_region: nextState })}
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold uppercase text-slate-500 mb-1">City (Manual Entry)</label>
                  <input
                    required
                    className="input"
                    placeholder="Enter city or town..."
                    value={form.city}
                    onChange={(e) => setForm({ ...form, city: e.target.value })}
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold uppercase text-slate-500 mb-1">Institutional Website</label>
                  <input className="input" value={form.website} onChange={(e) => setForm({ ...form, website: e.target.value })} placeholder="https://..." />
                </div>
                <div className="sm:col-span-2">
                  <label className="block text-xs font-semibold uppercase text-slate-500 mb-1">Official Physical Address</label>
                  <input required className="input" value={form.address} onChange={(e) => setForm({ ...form, address: e.target.value })} />
                </div>
                <div>
                  <label className="block text-xs font-semibold uppercase text-slate-500 mb-1">Official Email</label>
                  <input required type="email" className="input" value={form.official_email} onChange={(e) => setForm({ ...form, official_email: e.target.value })} />
                </div>
                <div>
                  <label className="block text-xs font-semibold uppercase text-slate-500 mb-1">Telephone</label>
                  <div className="flex gap-2">
                    <div className="w-36 shrink-0">
                      <SearchableSelect
                        ariaLabel="International Phone Code"
                        options={dialCodeOptions}
                        value={phoneCodeIso}
                        placeholder="+Code"
                        searchPlaceholder="Search country or +code..."
                        dropdownClassName="w-72"
                        onChange={(iso) => setPhoneCodeIso(iso)}
                      />
                    </div>
                    <input
                      required
                      type="tel"
                      className="input flex-1"
                      placeholder="20 7946 0100"
                      value={phoneLocal}
                      onChange={(e) => {
                        const val = e.target.value;
                        setPhoneLocal(val);
                        setForm({
                          ...form,
                          phone: val.trim() ? `${selectedDialCountry.dialCode} ${val.trim()}` : '',
                        });
                      }}
                    />
                  </div>
                </div>
              </div>
            )}

            {step === 3 && (
              <div className="grid sm:grid-cols-2 gap-4">
                <div className="sm:col-span-2">
                  <label className="block text-xs font-semibold uppercase text-slate-500 mb-1">Accreditation / Registration Number</label>
                  <input className="input" value={form.accreditation_number} onChange={(e) => setForm({ ...form, accreditation_number: e.target.value })} placeholder="ACCR-2026-001" />
                </div>
                <div>
                  <label className="block text-xs font-semibold uppercase text-slate-500 mb-1">Authorized Representative</label>
                  <input required className="input" value={form.rep_name} onChange={(e) => setForm({ ...form, rep_name: e.target.value })} />
                </div>
                <div>
                  <label className="block text-xs font-semibold uppercase text-slate-500 mb-1">Representative Designation</label>
                  <input required className="input" value={form.rep_designation} onChange={(e) => setForm({ ...form, rep_designation: e.target.value })} />
                </div>
                <div>
                  <label className="block text-xs font-semibold uppercase text-slate-500 mb-1">Primary Brand Color</label>
                  <input type="color" className="h-10 w-full rounded border border-slate-300" value={form.primary_color} onChange={(e) => setForm({ ...form, primary_color: e.target.value })} />
                </div>
                <div>
                  <label className="block text-xs font-semibold uppercase text-slate-500 mb-1">Accent Brand Color</label>
                  <input type="color" className="h-10 w-full rounded border border-slate-300" value={form.accent_color} onChange={(e) => setForm({ ...form, accent_color: e.target.value })} />
                </div>
              </div>
            )}

            {error && <p className="text-sm text-rose-600">{error}</p>}

            <div className="flex justify-between pt-4">
              {step > 1 ? (
                <button type="button" onClick={() => setStep((s) => (s === 3 ? 2 : 1))} className="btn-secondary">
                  Back
                </button>
              ) : (
                <span />
              )}
              {step < 3 ? (
                <button type="button" onClick={nextStep} className="btn-primary">
                  Next Step
                </button>
              ) : (
                <button type="submit" disabled={loading} className="btn-primary">
                  {loading ? 'Submitting Application...' : 'Complete Institutional Registration'}
                </button>
              )}
            </div>
          </form>
        </div>
      </main>
    </div>
  );
}
