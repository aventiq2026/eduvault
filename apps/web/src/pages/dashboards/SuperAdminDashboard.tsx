import { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Activity, Building2, CheckCircle, CreditCard, LifeBuoy, Settings, ShieldAlert, Trash2 } from 'lucide-react';
import { AccountSecurityPanel } from '../../components/AccountSecurityPanel';
import { DashboardShell, NavTab } from '../../components/DashboardShell';
import { StatusBadge } from '../../components/StatusBadge';
import { apiRequest } from '../../lib/api';

const TABS: NavTab[] = [
  { id: 'overview', label: 'Platform Analytics', icon: Activity },
  { id: 'institutions', label: 'Institutions', icon: Building2 },
  { id: 'organizations', label: 'Employer Orgs', icon: CheckCircle },
  { id: 'plans', label: 'Subscription Plans', icon: CreditCard },
  { id: 'audit', label: 'Security Audit Logs', icon: ShieldAlert },
  { id: 'support', label: 'Support Tickets', icon: LifeBuoy },
  { id: 'settings', label: 'Platform Security', icon: Settings },
];

export function SuperAdminDashboard() {
  const qc = useQueryClient();
  const [activeTab, setActiveTab] = useState('overview');
  const [feedback, setFeedback] = useState('');

  const { data: analytics } = useQuery<any>({
    queryKey: ['platform-analytics'],
    queryFn: () => apiRequest('/analytics/platform'),
  });
  const { data: institutions = [] } = useQuery<any[]>({
    queryKey: ['all-institutions'],
    queryFn: () => apiRequest('/institutions'),
  });
  const { data: organizations = [] } = useQuery<any[]>({
    queryKey: ['all-organizations'],
    queryFn: () => apiRequest('/verifications/organizations'),
    enabled: activeTab === 'organizations',
  });
  const { data: plans = [] } = useQuery<any[]>({
    queryKey: ['all-plans'],
    queryFn: () => apiRequest('/billing/plans'),
  });
  const { data: auditLogs = [] } = useQuery<any[]>({
    queryKey: ['audit-logs'],
    queryFn: () => apiRequest('/admin/audit-logs?limit=100'),
    enabled: activeTab === 'audit',
  });
  const { data: tickets = [] } = useQuery<any[]>({
    queryKey: ['support-tickets'],
    queryFn: () => apiRequest('/support/tickets'),
    enabled: activeTab === 'support',
  });

  const notify = (msg: string) => {
    setFeedback(msg);
    setTimeout(() => setFeedback(''), 5000);
  };

  return (
    <DashboardShell portalTitle="Platform Super Admin" tabs={TABS} activeTab={activeTab} onTabChange={setActiveTab}>
      {feedback && (
        <div className="mb-5 rounded-lg border border-royal-500/30 bg-royal-500/10 px-4 py-3 text-sm text-royal-700 dark:text-royal-300">
          {feedback}
        </div>
      )}

      {activeTab === 'overview' && (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {[
            { label: 'Total Institutions', val: analytics?.total_institutions ?? 0 },
            { label: 'Approved Institutions', val: analytics?.approved_institutions ?? 0 },
            { label: 'Pending Approval', val: analytics?.pending_institutions ?? 0 },
            { label: 'Total Registered Students', val: analytics?.total_students ?? 0 },
            { label: 'Signed Credentials Issued', val: analytics?.total_credentials_issued ?? 0 },
            { label: 'Verification Requests', val: analytics?.total_verification_requests ?? 0 },
            { label: 'Active Subscriptions', val: analytics?.active_subscriptions ?? 0 },
            { label: 'Total Revenue (USD)', val: `$${analytics?.total_revenue_usd ?? 0}` },
          ].map((m) => (
            <div key={m.label} className="card p-5">
              <p className="text-xs font-semibold uppercase text-slate-500">{m.label}</p>
              <p className="mt-2 text-3xl font-extrabold text-slate-900 dark:text-white">{m.val}</p>
            </div>
          ))}
        </div>
      )}

      {activeTab === 'institutions' && (
        <div className="card p-6 overflow-x-auto">
          <h2 className="font-bold text-slate-900 dark:text-white mb-4">Registered Institutions ({institutions.length})</h2>
          <table className="w-full text-left text-sm">
            <thead className="text-xs uppercase text-slate-500 border-b border-slate-200 dark:border-slate-800">
              <tr>
                <th className="py-2">Institution</th>
                <th className="py-2">Category & Country</th>
                <th className="py-2">Accreditation</th>
                <th className="py-2">Status</th>
                <th className="py-2">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {institutions.map((inst: any) => (
                <tr key={inst.id}>
                  <td className="py-2.5">
                    <p className="font-semibold">{inst.name}</p>
                    <p className="text-xs text-slate-500">{inst.official_email}</p>
                  </td>
                  <td className="py-2.5 text-xs">{inst.category} • {inst.country}</td>
                  <td className="py-2.5 font-mono text-xs">{inst.accreditation_number || '—'}</td>
                  <td className="py-2.5"><StatusBadge status={inst.status} /></td>
                  <td className="py-2.5 flex flex-wrap gap-1.5">
                    {inst.status !== 'approved' && (
                      <button
                        type="button"
                        onClick={async () => {
                          await apiRequest(`/institutions/${inst.id}/approve`, { method: 'POST' });
                          qc.invalidateQueries({ queryKey: ['all-institutions'] });
                          qc.invalidateQueries({ queryKey: ['platform-analytics'] });
                          notify(`Approved ${inst.name} & provisioned Ed25519 signing keys.`);
                        }}
                        className="btn-primary text-xs py-1 px-2.5"
                      >
                        Approve
                      </button>
                    )}
                    {inst.status === 'approved' && (
                      <button
                        type="button"
                        onClick={async () => {
                          await apiRequest(`/institutions/${inst.id}/suspend`, { method: 'POST' });
                          qc.invalidateQueries({ queryKey: ['all-institutions'] });
                          notify(`Toggled suspension for ${inst.name}.`);
                        }}
                        className="btn-secondary text-xs py-1 px-2.5 text-rose-600"
                      >
                        Suspend
                      </button>
                    )}
                    <button
                      type="button"
                      title={`Delete ${inst.name}`}
                      onClick={async () => {
                        if (!confirm(`Delete ${inst.name}? This will permanently remove the institution and all its records.`)) return;
                        try {
                          await apiRequest(`/institutions/${inst.id}`, { method: 'DELETE' });
                          qc.invalidateQueries({ queryKey: ['all-institutions'] });
                          qc.invalidateQueries({ queryKey: ['platform-analytics'] });
                          notify(`Deleted ${inst.name}.`);
                        } catch (err: any) {
                          notify(err?.message || `Failed to delete ${inst.name}.`);
                        }
                      }}
                      className="btn-secondary text-xs py-1 px-2 text-rose-600 hover:bg-rose-50 dark:hover:bg-rose-950/30 inline-flex items-center gap-1"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                      Delete
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {activeTab === 'plans' && (
        <div className="grid gap-4 md:grid-cols-3">
          {plans.map((p: any) => (
            <div key={p.id} className="card p-5">
              <div className="flex items-center justify-between">
                <h3 className="font-bold">{p.name}</h3>
                <StatusBadge status={p.target_type} />
              </div>
              <p className="mt-2 text-2xl font-extrabold">{p.currency} {p.price_amount} <span className="text-xs font-normal text-slate-500">/{p.billing_interval}</span></p>
              <p className="mt-1 font-mono text-xs text-slate-400">{p.code}</p>
            </div>
          ))}
        </div>
      )}

      {activeTab === 'audit' && (
        <div className="card p-6 overflow-x-auto">
          <h2 className="font-bold mb-4">Append-Only Security & Academic Audit Trail</h2>
          <table className="w-full text-left text-xs">
            <thead className="uppercase text-slate-500 border-b border-slate-200 dark:border-slate-800">
              <tr>
                <th className="py-2">Timestamp</th>
                <th className="py-2">Action</th>
                <th className="py-2">Resource</th>
                <th className="py-2">IP</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {auditLogs.map((l: any) => (
                <tr key={l.id}>
                  <td className="py-2 font-mono">{l.created_at?.slice(0, 19).replace('T', ' ')}</td>
                  <td className="py-2 font-semibold text-royal-600 dark:text-royal-400">{l.action}</td>
                  <td className="py-2">{l.resource_type} ({l.resource_id?.slice(0, 8) || '—'})</td>
                  <td className="py-2 font-mono">{l.ip_address || '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {activeTab === 'support' && (
        <div className="card p-6 space-y-3">
          <h2 className="font-bold">Support Center Tickets ({tickets.length})</h2>
          {tickets.length === 0 && <p className="text-sm text-slate-500">No open support tickets.</p>}
          {tickets.map((t: any) => (
            <div key={t.id} className="rounded-lg border border-slate-200 dark:border-slate-800 p-3 flex justify-between items-center text-sm">
              <div>
                <p className="font-semibold">{t.subject}</p>
                <p className="text-xs text-slate-500">{t.description}</p>
              </div>
              <StatusBadge status={t.status} />
            </div>
          ))}
        </div>
      )}

      {activeTab === 'organizations' && (
        <div className="card p-6 overflow-x-auto">
          <h2 className="font-bold mb-4">Registered Employers & Verifying Organizations ({organizations.length})</h2>
          <table className="w-full text-left text-sm">
            <thead className="text-xs uppercase text-slate-500 border-b border-slate-200 dark:border-slate-800">
              <tr>
                <th className="py-2">Organization</th>
                <th className="py-2">Type & Country</th>
                <th className="py-2">Official Email</th>
                <th className="py-2">Status</th>
                <th className="py-2">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {organizations.map((org: any) => (
                <tr key={org.id}>
                  <td className="py-2.5 font-semibold">{org.name}</td>
                  <td className="py-2.5 text-xs capitalize">{org.org_type} • {org.country}</td>
                  <td className="py-2.5 text-xs">{org.official_email}</td>
                  <td className="py-2.5"><StatusBadge status={org.is_verified ? 'verified' : 'pending'} /></td>
                  <td className="py-2.5">
                    {!org.is_verified && (
                      <button
                        type="button"
                        onClick={async () => {
                          await apiRequest(`/verifications/organizations/${org.id}/verify`, { method: 'POST' });
                          qc.invalidateQueries({ queryKey: ['all-organizations'] });
                          notify(`Verified ${org.name}.`);
                        }}
                        className="btn-primary text-xs py-1 px-2.5"
                      >
                        Verify Organization
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {activeTab === 'settings' && <AccountSecurityPanel />}
    </DashboardShell>
  );
}
