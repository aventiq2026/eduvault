import React, { useEffect, useState } from 'react';
import { CheckCircle2, FileUp, QrCode, Search, ShieldAlert, ShieldCheck } from 'lucide-react';
import { useParams } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { Navbar } from '../components/Navbar';
import { StatusBadge } from '../components/StatusBadge';
import { apiRequest } from '../lib/api';

export function VerifyPage() {
  const { t } = useTranslation();
  const { code: urlCode } = useParams();
  const [code, setCode] = useState(urlCode || '');
  const [result, setResult] = useState<any | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const verifyByCode = async (targetCode: string) => {
    if (!targetCode.trim()) return;
    setLoading(true);
    setError('');
    try {
      const data = await apiRequest(`/public/verify/${encodeURIComponent(targetCode.trim())}`);
      setResult(data);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (urlCode) {
      verifyByCode(urlCode);
    }
  }, [urlCode]);

  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setLoading(true);
    setError('');
    try {
      const form = new FormData();
      form.append('file', file);
      const data = await apiRequest('/public/verify/upload', { method: 'POST', body: form }, true);
      setResult(data);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex flex-col">
      <Navbar />
      <main className="mx-auto max-w-3xl w-full px-4 py-12 sm:px-6">
        <div className="text-center mb-8">
          <div className="inline-flex h-12 w-12 items-center justify-center rounded-xl bg-royal-600/10 text-royal-600 dark:text-royal-400 mb-3">
            <QrCode className="h-6 w-6" />
          </div>
          <h1 className="text-3xl font-extrabold text-slate-900 dark:text-white">
            {t('verifyHeading')}
          </h1>
          <p className="mt-2 text-sm text-slate-600 dark:text-slate-400">
            {t('verifySub')}
          </p>
        </div>

        <div className="card p-6 space-y-6">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              verifyByCode(code);
            }}
            className="flex flex-col sm:flex-row gap-3"
          >
            <input
              type="text"
              value={code}
              onChange={(e) => setCode(e.target.value)}
              placeholder="Enter Verification Code or Graduate PIN (e.g. VRF-... or EDV-PIN-...)"
              className="input flex-1 uppercase font-mono"
            />
            <button type="submit" disabled={loading} className="btn-primary shrink-0">
              <Search className="h-4 w-4" /> {loading ? '...' : t('verifyBtn')}
            </button>
          </form>

          <div className="relative flex items-center">
            <div className="flex-grow border-t border-slate-200 dark:border-slate-800" />
            <span className="mx-3 text-xs font-semibold uppercase text-slate-400">OR VERIFY PDF FILE INTEGRITY</span>
            <div className="flex-grow border-t border-slate-200 dark:border-slate-800" />
          </div>

          <label className="flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed border-slate-300 dark:border-slate-700 p-6 hover:border-royal-500 transition">
            <FileUp className="h-7 w-7 text-slate-400 mb-2" />
            <span className="text-sm font-semibold text-slate-700 dark:text-slate-200">
              {t('verifyUploadTitle')}
            </span>
            <span className="text-xs text-slate-500 mt-1">Detects any unauthorized alteration immediately</span>
            <input type="file" accept="application/pdf" className="hidden" onChange={handleFileUpload} />
          </label>

          {error && (
            <div className="rounded-lg border border-rose-200 bg-rose-50 dark:bg-rose-950/40 dark:border-rose-900 p-4 text-sm text-rose-700 dark:text-rose-300">
              {error}
            </div>
          )}

          {result && (
            <div
              className={`rounded-xl border p-6 ${
                result.valid
                  ? 'border-emerald-200 bg-emerald-50/70 dark:border-emerald-900 dark:bg-emerald-950/30'
                  : 'border-rose-200 bg-rose-50/70 dark:border-rose-900 dark:bg-rose-950/30'
              }`}
            >
              <div className="flex items-start justify-between gap-4">
                <div className="flex items-center gap-3">
                  {result.valid ? (
                    <CheckCircle2 className="h-7 w-7 text-emerald-600 dark:text-emerald-400 shrink-0" />
                  ) : (
                    <ShieldAlert className="h-7 w-7 text-rose-600 dark:text-rose-400 shrink-0" />
                  )}
                  <div>
                    <h2 className="text-lg font-bold text-slate-900 dark:text-white">
                      {result.valid ? 'Authentic & Cryptographically Verified' : 'Verification Failed / Alert'}
                    </h2>
                    <p className="text-sm text-slate-700 dark:text-slate-300">{result.message}</p>
                  </div>
                </div>
                <StatusBadge status={result.outcome} />
              </div>

              {result.document_ref && (
                <dl className="mt-5 grid grid-cols-1 sm:grid-cols-2 gap-3 border-t border-slate-200/70 dark:border-slate-800 pt-4 text-sm">
                  <div>
                    <dt className="text-xs text-slate-500">Issuing Institution</dt>
                    <dd className="font-semibold text-slate-900 dark:text-white">{result.institution_name || 'N/A'}</dd>
                  </div>
                  <div>
                    <dt className="text-xs text-slate-500">Document Reference</dt>
                    <dd className="font-mono font-semibold text-slate-900 dark:text-white">{result.document_ref}</dd>
                  </div>
                  {result.holder_name && (
                    <div>
                      <dt className="text-xs text-slate-500">Credential Holder</dt>
                      <dd className="font-semibold text-slate-900 dark:text-white">{result.holder_name}</dd>
                    </div>
                  )}
                  {result.programme && (
                    <div>
                      <dt className="text-xs text-slate-500">Programme / Standing</dt>
                      <dd className="font-semibold text-slate-900 dark:text-white">
                        {result.programme} • {result.standing}
                      </dd>
                    </div>
                  )}
                  {result.document_hash && (
                    <div className="sm:col-span-2">
                      <dt className="text-xs text-slate-500">SHA-256 Digest & Ed25519 Key ID</dt>
                      <dd className="font-mono text-xs break-all text-slate-700 dark:text-slate-300">
                        {result.document_hash} ({result.signing_key_id})
                      </dd>
                    </div>
                  )}
                </dl>
              )}
            </div>
          )}
        </div>

        <p className="mt-6 flex items-center justify-center gap-2 text-xs text-slate-500 dark:text-slate-400">
          <ShieldCheck className="h-4 w-4 text-royal-600" />
          Privacy-preserving verification: full course grades are only shared when explicitly authorized by the student.
        </p>
      </main>
    </div>
  );
}
