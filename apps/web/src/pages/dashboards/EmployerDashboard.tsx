import { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Building, CreditCard, FileCheck2, Search, Settings, ShieldCheck } from 'lucide-react';
import { Link, useNavigate } from 'react-router-dom';
import { AccountSecurityPanel } from '../../components/AccountSecurityPanel';
import { DashboardShell, NavTab } from '../../components/DashboardShell';
import { SearchableSelect } from '../../components/SearchableSelect';
import { StatusBadge } from '../../components/StatusBadge';
import { apiRequest } from '../../lib/api';
import { WORLD_COUNTRIES } from '../../lib/worldLocations';

const TABS: NavTab[] = [
  { id: 'verify', label: 'Verification Requests', icon: ShieldCheck },
  { id: 'org', label: 'Organization Profile', icon: Building },
  { id: 'billing', label: 'Verification Plans', icon: CreditCard },
  { id: 'settings', label: 'Security & Settings', icon: Settings },
];

export function EmployerDashboard() {
  const qc = useQueryClient();
  const navigate = useNavigate();
  const [activeTab, setActiveTab] = useState('verify');
  const [verifCode, setVerifCode] = useState('');
  const [purpose, setPurpose] = useState('Pre-Employment Academic Verification');
  const [orgForm, setOrgForm] = useState({ name: '', org_type: 'employer', country: 'United States', official_email: '' });
  const [checkingOutPlan, setCheckingOutPlan] = useState<string | null>(null);
  const [feedback, setFeedback] = useState('');

  const { data: orgs = [] } = useQuery<any[]>({
    queryKey: ['my-orgs'],
    queryFn: () => apiRequest('/verifications/organizations'),
  });
  const activeOrg = orgs[0];
  const { data: requests = [] } = useQuery<any[]>({
    queryKey: ['emp-verifications'],
    queryFn: () => apiRequest('/verifications/requests'),
  });
  const { data: plans = [] } = useQuery<any[]>({
    queryKey: ['emp-plans', activeOrg?.country],
    queryFn: () =>
      apiRequest(`/billing/plans?target_type=employer&country=${encodeURIComponent(activeOrg?.country || '')}`),
    enabled: Boolean(activeOrg) && activeTab === 'billing',
  });

  return (
    <DashboardShell portalTitle="Employer & Verifier Portal" tabs={TABS} activeTab={activeTab} onTabChange={setActiveTab}>
      {feedback && (
        <div className="mb-5 rounded-lg border border-royal-500/30 bg-royal-500/10 px-4 py-3 text-sm text-royal-700 dark:text-royal-300">
          {feedback}
        </div>
      )}

      {!activeOrg ? (
        <div className="card p-6 max-w-xl">
          <h2 className="text-lg font-bold">Register Your Organization</h2>
          <p className="text-xs text-slate-500 mt-1">Verify your company, university, or licensing body to submit candidate-consented verification requests.</p>
          <form
            className="mt-4 space-y-3"
            onSubmit={async (e) => {
              e.preventDefault();
              await apiRequest('/verifications/organizations', { method: 'POST', body: JSON.stringify(orgForm) });
              qc.invalidateQueries({ queryKey: ['my-orgs'] });
              setFeedback('Organization registered.');
            }}
          >
            <input required placeholder="Organization Name" className="input" value={orgForm.name} onChange={(e) => setOrgForm({ ...orgForm, name: e.target.value })} />
            <select className="input" value={orgForm.org_type} onChange={(e) => setOrgForm({ ...orgForm, org_type: e.target.value })}>
              <option value="employer">Employer / Recruiter</option>
              <option value="university">University / Admissions Office</option>
              <option value="scholarship">Scholarship Organization</option>
              <option value="government">Government Agency</option>
              <option value="licensing">Professional Licensing Body</option>
              <option value="evaluation">Credential Evaluation Agency</option>
            </select>
            <SearchableSelect
              ariaLabel="Organization Country"
              options={WORLD_COUNTRIES.map((c) => ({
                value: c.name,
                label: c.name,
                badge: c.code,
                searchTerms: `${c.code} ${c.dialCode}`,
              }))}
              value={orgForm.country}
              placeholder="Select country..."
              searchPlaceholder="Search country..."
              onChange={(nextCountry) => setOrgForm({ ...orgForm, country: nextCountry })}
            />
            <input required type="email" placeholder="Official Email" className="input" value={orgForm.official_email} onChange={(e) => setOrgForm({ ...orgForm, official_email: e.target.value })} />
            <button className="btn-primary w-full">Register Organization</button>
          </form>
        </div>
      ) : (
        <>
          {activeTab === 'verify' && (
            <div className="space-y-6">
              <div className="card p-6 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <h2 className="font-bold text-slate-900 dark:text-white flex items-center gap-2">
                      <FileCheck2 className="h-4 w-4 text-royal-600" /> Request Candidate-Consented Verification
                    </h2>
                    <p className="text-xs text-slate-500">Enter the candidate&apos;s credential verification code. The candidate must grant consent before protected records are released.</p>
                  </div>
                  <Link to="/verify" className="btn-secondary text-xs">
                    <Search className="h-3.5 w-3.5" /> Instant Public QR/PDF Check
                  </Link>
                </div>
                <form
                  className="grid sm:grid-cols-3 gap-3"
                  onSubmit={async (e) => {
                    e.preventDefault();
                    try {
                      await apiRequest('/verifications/requests', {
                        method: 'POST',
                        body: JSON.stringify({ organization_id: activeOrg.id, verification_code: verifCode, purpose }),
                      });
                      setVerifCode('');
                      qc.invalidateQueries({ queryKey: ['emp-verifications'] });
                      setFeedback('Verification request sent. Awaiting candidate consent.');
                    } catch (err: any) {
                      setFeedback(err.message);
                    }
                  }}
                >
                  <input required placeholder="Verification Code (VRF-...)" className="input uppercase font-mono" value={verifCode} onChange={(e) => setVerifCode(e.target.value)} />
                  <input required placeholder="Purpose" className="input" value={purpose} onChange={(e) => setPurpose(e.target.value)} />
                  <button className="btn-primary">Submit Verification Request</button>
                </form>
              </div>

              <div className="card p-6 overflow-x-auto">
                <h2 className="font-bold mb-4">Verification History & Reports ({requests.length})</h2>
                <table className="w-full text-left text-sm">
                  <thead className="text-xs uppercase text-slate-500 border-b border-slate-200 dark:border-slate-800">
                    <tr>
                      <th className="py-2">Institution</th>
                      <th className="py-2">Document Ref</th>
                      <th className="py-2">Consent</th>
                      <th className="py-2">Verification Status</th>
                      <th className="py-2">Cryptographic Outcome</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                    {requests.map((r: any) => (
                      <tr key={r.id}>
                        <td className="py-2.5 font-medium">{r.institution_name}</td>
                        <td className="py-2.5 font-mono text-xs">{r.document_ref}</td>
                        <td className="py-2.5"><StatusBadge status={r.consent_status} /></td>
                        <td className="py-2.5"><StatusBadge status={r.verification_status} /></td>
                        <td className="py-2.5 text-xs font-semibold">{r.report?.outcome || 'Awaiting consent'}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {activeTab === 'org' && (
            <div className="card p-6 max-w-lg space-y-2 text-sm">
              <h2 className="text-lg font-bold">{activeOrg.name}</h2>
              <p className="text-slate-500 capitalize">Type: {activeOrg.org_type}</p>
              <p className="text-slate-500">Country: {activeOrg.country}</p>
              <p className="text-slate-500">Email: {activeOrg.official_email}</p>
              <div className="pt-2"><StatusBadge status={activeOrg.is_verified ? 'verified' : 'pending'} /></div>
            </div>
          )}

          {activeTab === 'billing' && (
            <div className="space-y-4">
              <div className="rounded-xl border border-royal-500/25 bg-royal-500/5 px-4 py-3 text-xs text-slate-600 dark:text-slate-300">
                Showing verification plans localized for <b>{activeOrg.country}</b> ({plans[0]?.display_currency || 'USD'}).
              </div>
              <div className="grid gap-5 md:grid-cols-2">
                {plans.map((p: any) => (
                  <div key={p.id} className="card p-6 flex flex-col justify-between">
                    <div>
                      <h3 className="font-bold text-lg">{p.name}</h3>
                      <p className="mt-2 text-2xl font-extrabold">
                        {p.display_symbol || `${p.currency} `}
                        {Number(p.display_amount ?? p.price_amount).toLocaleString()}
                        <span className="text-xs font-normal text-slate-500">
                          {' '}({p.display_currency || p.currency}) / {p.billing_interval.replace(/_/g, ' ')}
                        </span>
                      </p>
                      <ul className="mt-4 space-y-1 text-xs text-slate-600 dark:text-slate-300">
                        {(p.features || []).map((f: string) => <li key={f}>• {f}</li>)}
                      </ul>
                    </div>
                    <button
                      type="button"
                      disabled={checkingOutPlan === p.code}
                      onClick={async () => {
                        setCheckingOutPlan(p.code);
                        try {
                          const res = await apiRequest('/billing/checkout', {
                            method: 'POST',
                            body: JSON.stringify({
                              plan_code: p.code,
                              organization_id: activeOrg.id,
                              country: activeOrg.country,
                              localize_currency: true,
                            }),
                          });
                          if (res.mode === 'live' && res.checkout_url) {
                            window.location.href = res.checkout_url;
                          } else {
                            navigate(`/billing/checkout?provider=${res.provider}&ref=${res.provider_reference}`);
                          }
                        } catch (err: any) {
                          setFeedback(err?.message || 'Unable to start payment checkout.');
                        } finally {
                          setCheckingOutPlan(null);
                        }
                      }}
                      className="btn-primary mt-6 disabled:opacity-60"
                    >
                      {checkingOutPlan === p.code ? 'Starting checkout...' : `Select Plan (${p.display_currency || p.currency})`}
                    </button>
                  </div>
                ))}
              </div>
            </div>
          )}
        </>
      )}

      {activeTab === 'settings' && <AccountSecurityPanel />}
    </DashboardShell>
  );
}
