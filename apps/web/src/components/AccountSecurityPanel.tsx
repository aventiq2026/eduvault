import React, { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Download, KeyRound, LifeBuoy, MonitorSmartphone, ShieldCheck, Trash2 } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { clearAuthTokens, apiRequest } from '../lib/api';
import { StatusBadge } from './StatusBadge';

export function AccountSecurityPanel({ institutionId }: { institutionId?: string }) {
  const { user, refreshUser } = useAuth();
  const qc = useQueryClient();
  const [fullName, setFullName] = useState(user?.full_name || '');
  const [mfaSecret, setMfaSecret] = useState<{ secret: string; provisioning_uri: string } | null>(null);
  const [mfaCode, setMfaCode] = useState('');
  const [ticketForm, setTicketForm] = useState({ subject: '', description: '', priority: 'normal' });
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [msg, setMsg] = useState('');

  const { data: sessions = [] } = useQuery<any[]>({
    queryKey: ['my-sessions'],
    queryFn: () => apiRequest('/auth/sessions'),
  });
  const { data: tickets = [] } = useQuery<any[]>({
    queryKey: ['my-tickets'],
    queryFn: () => apiRequest('/support/tickets'),
  });

  const flash = (m: string) => {
    setMsg(m);
    setTimeout(() => setMsg(''), 5000);
  };

  const handleExport = async () => {
    const data = await apiRequest('/auth/data-export');
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `eduvault-data-export-${user?.id?.slice(0, 8)}.json`;
    a.click();
    URL.revokeObjectURL(url);
    flash('Personal & academic profile data exported.');
  };

  return (
    <div className="space-y-6">
      {msg && (
        <div className="rounded-lg border border-royal-500/30 bg-royal-500/10 px-4 py-3 text-sm text-royal-700 dark:text-royal-300">
          {msg}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-2">
        {/* Profile */}
        <div className="card p-6 space-y-4">
          <h2 className="font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <ShieldCheck className="h-4 w-4 text-royal-600" /> Profile & Preferences
          </h2>
          <form
            className="space-y-3"
            onSubmit={async (e) => {
              e.preventDefault();
              await apiRequest('/auth/me', { method: 'PATCH', body: JSON.stringify({ full_name: fullName }) });
              await refreshUser();
              flash('Profile updated.');
            }}
          >
            <div>
              <label className="block text-xs font-semibold uppercase text-slate-500 mb-1">Full Name</label>
              <input required className="input" value={fullName} onChange={(e) => setFullName(e.target.value)} />
            </div>
            <button type="submit" className="btn-primary text-xs">Save Profile</button>
          </form>

          <div className="border-t border-slate-200 dark:border-slate-800 pt-4 flex flex-wrap items-center justify-between gap-2">
            <button type="button" onClick={handleExport} className="btn-secondary text-xs">
              <Download className="h-3.5 w-3.5" /> Export My Data (JSON)
            </button>
            {user?.role !== 'super_admin' && (
              !confirmDelete ? (
                <button
                  type="button"
                  onClick={() => setConfirmDelete(true)}
                  className="text-xs font-semibold text-rose-600 hover:underline flex items-center gap-1"
                >
                  <Trash2 className="h-3.5 w-3.5" /> Delete My Account
                </button>
              ) : (
                <div className="flex items-center gap-2">
                  <span className="text-xs text-rose-600 font-semibold">Permanently delete login?</span>
                  <button
                    type="button"
                    onClick={async () => {
                      try {
                        await apiRequest('/auth/me', { method: 'DELETE' });
                        clearAuthTokens();
                        window.location.href = '/login';
                      } catch (err: any) {
                        flash(err.message);
                        setConfirmDelete(false);
                      }
                    }}
                    className="rounded-lg bg-rose-600 hover:bg-rose-700 text-white px-2.5 py-1 text-xs font-semibold"
                  >
                    Confirm Delete
                  </button>
                  <button
                    type="button"
                    onClick={() => setConfirmDelete(false)}
                    className="btn-secondary text-xs py-1 px-2.5"
                  >
                    Cancel
                  </button>
                </div>
              )
            )}
          </div>
        </div>

        {/* Two-Factor Authentication */}
        <div className="card p-6 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="font-bold text-slate-900 dark:text-white flex items-center gap-2">
              <KeyRound className="h-4 w-4 text-royal-600" /> Two-Factor Authentication (TOTP)
            </h2>
            <StatusBadge status={user?.mfa_enabled ? 'active' : 'pending'} />
          </div>
          {user?.mfa_enabled ? (
            <p className="text-xs text-emerald-600 font-medium">
              TOTP Two-Factor Authentication is enabled and protecting your account.
            </p>
          ) : !mfaSecret ? (
            <button
              type="button"
              onClick={async () => {
                const res = await apiRequest('/auth/mfa/setup', { method: 'POST' });
                setMfaSecret(res);
              }}
              className="btn-primary text-xs"
            >
              Configure Authenticator App (2FA)
            </button>
          ) : (
            <form
              className="space-y-3"
              onSubmit={async (e) => {
                e.preventDefault();
                try {
                  await apiRequest('/auth/mfa/verify', { method: 'POST', body: JSON.stringify({ code: mfaCode }) });
                  setMfaSecret(null);
                  await refreshUser();
                  flash('Two-factor authentication enabled!');
                } catch (err: any) {
                  flash(err.message);
                }
              }}
            >
              <p className="text-xs text-slate-500">
                Add this Base32 key to Google Authenticator, Authy, or 1Password:
              </p>
              <code className="block rounded bg-slate-100 dark:bg-slate-800 p-2 text-xs font-mono break-all">
                {mfaSecret.secret}
              </code>
              <div className="flex gap-2">
                <input
                  required
                  minLength={6}
                  maxLength={6}
                  placeholder="6-digit code"
                  className="input font-mono"
                  value={mfaCode}
                  onChange={(e) => setMfaCode(e.target.value)}
                />
                <button type="submit" className="btn-primary text-xs shrink-0">Verify & Enable</button>
              </div>
            </form>
          )}
        </div>
      </div>

      {/* Active Sessions */}
      <div className="card p-6 space-y-3">
        <h2 className="font-bold text-slate-900 dark:text-white flex items-center gap-2">
          <MonitorSmartphone className="h-4 w-4 text-royal-600" /> Active Login Sessions ({sessions.length})
        </h2>
        <div className="divide-y divide-slate-200 dark:divide-slate-800 text-xs">
          {sessions.map((s: any) => (
            <div key={s.id} className="py-2.5 flex items-center justify-between gap-3">
              <div>
                <p className="font-semibold text-slate-800 dark:text-slate-200">{s.user_agent || 'Web / API Client'}</p>
                <p className="text-slate-500 font-mono">IP: {s.ip_address || 'Local'} • Started {s.created_at?.slice(0, 16).replace('T', ' ')}</p>
              </div>
              <button
                type="button"
                onClick={async () => {
                  await apiRequest(`/auth/sessions/${s.id}`, { method: 'DELETE' });
                  qc.invalidateQueries({ queryKey: ['my-sessions'] });
                  flash('Session revoked.');
                }}
                className="btn-secondary text-xs text-rose-600 py-1 px-2.5"
              >
                <Trash2 className="h-3.5 w-3.5" /> Revoke
              </button>
            </div>
          ))}
        </div>
      </div>

      {/* Support Center */}
      <div className="card p-6 space-y-4">
        <h2 className="font-bold text-slate-900 dark:text-white flex items-center gap-2">
          <LifeBuoy className="h-4 w-4 text-royal-600" /> Support Center & Academic Dispute Desk
        </h2>
        <form
          className="grid sm:grid-cols-4 gap-3"
          onSubmit={async (e) => {
            e.preventDefault();
            await apiRequest('/support/tickets', {
              method: 'POST',
              body: JSON.stringify({ ...ticketForm, institution_id: institutionId }),
            });
            setTicketForm({ subject: '', description: '', priority: 'normal' });
            qc.invalidateQueries({ queryKey: ['my-tickets'] });
            flash('Support ticket submitted.');
          }}
        >
          <input required placeholder="Subject" className="input" value={ticketForm.subject} onChange={(e) => setTicketForm({ ...ticketForm, subject: e.target.value })} />
          <input required placeholder="Describe your issue or record inquiry" className="input sm:col-span-2" value={ticketForm.description} onChange={(e) => setTicketForm({ ...ticketForm, description: e.target.value })} />
          <button type="submit" className="btn-primary text-xs">Submit Ticket</button>
        </form>
        {tickets.length > 0 && (
          <div className="space-y-2 pt-2">
            {tickets.map((t: any) => (
              <div key={t.id} className="flex items-center justify-between rounded-lg border border-slate-200 dark:border-slate-800 p-2.5 text-xs">
                <span><strong>{t.subject}</strong> — {t.description}</span>
                <StatusBadge status={t.status} />
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
