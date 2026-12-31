import { useEffect, useState } from 'react';
import { CheckCircle2, CreditCard, RefreshCw, XCircle } from 'lucide-react';
import { Link, useSearchParams } from 'react-router-dom';
import { Navbar } from '../components/Navbar';
import { StatusBadge } from '../components/StatusBadge';
import { apiRequest } from '../lib/api';

export function CheckoutCallbackPage() {
  const [params] = useSearchParams();
  const provider = params.get('provider') || 'flutterwave';
  const ref = params.get('ref') || '';
  const [payment, setPayment] = useState<any | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const verifyPayment = async () => {
    if (!ref) return;
    setLoading(true);
    setError('');
    try {
      const data = await apiRequest(`/billing/payments/${encodeURIComponent(ref)}/verify`, { method: 'POST' });
      setPayment(data);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    verifyPayment();
  }, [ref]);

  const completeSandbox = async (outcome: 'succeeded' | 'failed') => {
    setLoading(true);
    setError('');
    try {
      const data = await apiRequest(
        `/billing/sandbox/${encodeURIComponent(ref)}/complete?outcome=${outcome}`,
        { method: 'POST' }
      );
      setPayment(data);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex flex-col">
      <Navbar />
      <main className="mx-auto max-w-xl w-full px-4 py-14">
        <div className="card p-7 space-y-5">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2.5">
              <CreditCard className="h-6 w-6 text-royal-600" />
              <h1 className="text-xl font-extrabold text-slate-900 dark:text-white">Payment Checkout & Verification</h1>
            </div>
            {payment && <StatusBadge status={payment.status} />}
          </div>

          {!ref ? (
            <p className="text-sm text-slate-500">Missing payment reference in URL.</p>
          ) : (
            <>
              <div className="rounded-lg bg-slate-50 dark:bg-slate-800/60 p-4 text-sm space-y-1">
                <p>
                  <span className="text-slate-500">Gateway:</span>{' '}
                  <strong className="uppercase">{provider}</strong>
                </p>
                <p>
                  <span className="text-slate-500">Reference:</span>{' '}
                  <span className="font-mono font-semibold">{ref}</span>
                </p>
                {payment && (
                  <>
                    <p>
                      <span className="text-slate-500">Invoice:</span>{' '}
                      <span className="font-mono">{payment.invoice_number}</span>
                    </p>
                    <p>
                      <span className="text-slate-500">Amount:</span>{' '}
                      <strong>
                        {payment.currency} {payment.amount?.toFixed?.(2)}
                      </strong>
                    </p>
                    <p>
                      <span className="text-slate-500">Purpose:</span> {payment.purpose}
                    </p>
                  </>
                )}
              </div>

              {error && (
                <div className="rounded-lg border border-rose-200 bg-rose-50 dark:bg-rose-950/40 p-3 text-sm text-rose-700 dark:text-rose-300">
                  {error}
                </div>
              )}

              {payment?.status === 'succeeded' && (
                <div className="flex items-center gap-2 text-emerald-600 dark:text-emerald-400 font-semibold text-sm">
                  <CheckCircle2 className="h-5 w-5" /> Payment verified on backend and applied to your account.
                </div>
              )}

              {payment?.status === 'failed' && (
                <div className="flex items-center gap-2 text-rose-600 dark:text-rose-400 font-semibold text-sm">
                  <XCircle className="h-5 w-5" /> Payment did not complete.
                </div>
              )}

              {payment?.status === 'pending' && payment?.mode === 'sandbox' && (
                <div className="rounded-lg border border-amber-200 dark:border-amber-800 bg-amber-50/70 dark:bg-amber-950/30 p-4 space-y-3">
                  <p className="text-xs font-semibold uppercase text-amber-800 dark:text-amber-300">
                    Development Sandbox Mode (No Live Gateway Key Configured)
                  </p>
                  <p className="text-xs text-slate-600 dark:text-slate-300">
                    Simulate the server-side provider settlement callback to complete or fail this transaction:
                  </p>
                  <div className="flex gap-2">
                    <button
                      type="button"
                      disabled={loading}
                      onClick={() => completeSandbox('succeeded')}
                      className="btn-primary text-xs"
                    >
                      Simulate Succeeded Payment
                    </button>
                    <button
                      type="button"
                      disabled={loading}
                      onClick={() => completeSandbox('failed')}
                      className="btn-secondary text-xs text-rose-600"
                    >
                      Simulate Failed Payment
                    </button>
                  </div>
                </div>
              )}

              <div className="flex items-center justify-between pt-2">
                <button type="button" onClick={verifyPayment} disabled={loading} className="btn-secondary text-xs">
                  <RefreshCw className="h-3.5 w-3.5" /> Re-check Status
                </button>
                <Link to="/dashboard" className="btn-primary text-xs">
                  Return to Dashboard
                </Link>
              </div>
            </>
          )}
        </div>
      </main>
    </div>
  );
}
