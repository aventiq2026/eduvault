import { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import {
  Award,
  Bell,
  Download,
  FileText,
  LayoutDashboard,
  Link2,
  PlusCircle,
  Settings,
  ShieldCheck,
  TrendingUp,
  Users,
} from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { AccountSecurityPanel } from '../../components/AccountSecurityPanel';
import { DashboardShell, NavTab } from '../../components/DashboardShell';
import { StatusBadge } from '../../components/StatusBadge';
import { apiRequest, openSignedCredentialPdf } from '../../lib/api';

const TABS: NavTab[] = [
  { id: 'overview', label: 'Overview', icon: LayoutDashboard },
  { id: 'results', label: 'My Results', icon: Award },
  { id: 'transcripts', label: 'My Transcripts', icon: FileText },
  { id: 'shares', label: 'Share Records', icon: Link2 },
  { id: 'guardians', label: 'Parents & Guardians', icon: Users },
  { id: 'consents', label: 'Verification Consents', icon: ShieldCheck },
  { id: 'notifications', label: 'Notifications', icon: Bell },
  { id: 'settings', label: 'Security & Settings', icon: Settings },
];

export function StudentDashboard() {
  const qc = useQueryClient();
  const navigate = useNavigate();
  const [activeTab, setActiveTab] = useState('overview');
  const [feedback, setFeedback] = useState('');
  const [reqType, setReqType] = useState('official');
  const [purpose, setPurpose] = useState('Graduate Admission / Employment');
  const [recipientOrgName, setRecipientOrgName] = useState('');
  const [recipientOrgEmail, setRecipientOrgEmail] = useState('');
  const [shareRecipient, setShareRecipient] = useState('');

  const { data: profiles = [] } = useQuery<any[]>({
    queryKey: ['student-profiles'],
    queryFn: () => apiRequest('/student/profiles'),
  });
  const { data: transcriptReqs = [] } = useQuery<any[]>({
    queryKey: ['student-transcript-reqs'],
    queryFn: () => apiRequest('/transcripts/requests'),
  });
  const { data: credentials = [] } = useQuery<any[]>({
    queryKey: ['student-credentials'],
    queryFn: () => apiRequest('/credentials'),
  });
  const { data: shares = [] } = useQuery<any[]>({
    queryKey: ['student-shares'],
    queryFn: () => apiRequest('/shares'),
  });
  const { data: pinData } = useQuery<{ eligible_graduated_profiles: any[]; pins: any[] }>({
    queryKey: ['student-verification-pins'],
    queryFn: () => apiRequest('/student/verification-pins'),
  });
  const { data: guardians = [] } = useQuery<any[]>({
    queryKey: ['student-guardians'],
    queryFn: () => apiRequest('/student/guardians'),
  });
  const { data: consents = [] } = useQuery<any[]>({
    queryKey: ['student-consents'],
    queryFn: () => apiRequest('/verifications/requests'),
  });
  const { data: notifications = [] } = useQuery<any[]>({
    queryKey: ['notifications'],
    queryFn: () => apiRequest('/notifications'),
  });

  const [selectedProfileIdx, setSelectedProfileIdx] = useState(0);
  const activeProfile = profiles[selectedProfileIdx] || profiles[0];
  const unread = notifications.filter((n: any) => !n.is_read).length;

  // Claim / Link another school or postgraduate (M.Sc. / Ph.D.) record registered under a different institutional email
  const [showClaimPanel, setShowClaimPanel] = useState(false);
  const [claimForm, setClaimForm] = useState({ institution_id: '', student_number: '', school_email: '' });
  const [claimSession, setClaimSession] = useState<any | null>(null);
  const [claimOtp, setClaimOtp] = useState('');

  const { data: approvedInstitutions = [] } = useQuery<any[]>({
    queryKey: ['approved-institutions-for-claim'],
    queryFn: () => apiRequest('/student/approved-institutions'),
    enabled: showClaimPanel || !activeProfile,
  });

  const handleInitiateClaim = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const res = await apiRequest('/student/claim-record/initiate', {
        method: 'POST',
        body: JSON.stringify(claimForm),
      });
      setClaimSession(res);
      if (res.dev_verification_code) {
        setClaimOtp(res.dev_verification_code);
      }
      notify(res.message);
    } catch (err: any) {
      notify(err.message);
    }
  };

  const handleConfirmClaim = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!claimSession) return;
    try {
      const res = await apiRequest('/student/claim-record/confirm', {
        method: 'POST',
        body: JSON.stringify({ claim_token: claimSession.claim_token, verification_code: claimOtp }),
      });
      setClaimSession(null);
      setClaimOtp('');
      setClaimForm({ institution_id: '', student_number: '', school_email: '' });
      setShowClaimPanel(false);
      await qc.invalidateQueries({ queryKey: ['student-profiles'] });
      qc.invalidateQueries({ queryKey: ['student-transcript-reqs'] });
      qc.invalidateQueries({ queryKey: ['student-credentials'] });
      qc.invalidateQueries({ queryKey: ['notifications'] });
      notify(`Linked ${res.institution_name} (${res.student_number}) to your EduRec passport!`);
    } catch (err: any) {
      notify(err.message);
    }
  };

  const notify = (msg: string) => {
    setFeedback(msg);
    setTimeout(() => setFeedback(''), 5000);
  };

  return (
    <DashboardShell
      portalTitle="Student Portal"
      tabs={TABS}
      activeTab={activeTab}
      onTabChange={setActiveTab}
      unreadNotifications={unread}
    >
      {feedback && (
        <div className="mb-5 rounded-lg border border-royal-500/30 bg-royal-500/10 px-4 py-3 text-sm font-medium text-royal-700 dark:text-royal-300">
          {feedback}
        </div>
      )}

      {/* Lifelong Academic Passport & Multi-Institution Linker */}
      <div className="mb-5 card p-4 space-y-4 border-royal-500/30">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <p className="text-xs font-bold uppercase tracking-wider text-royal-700 dark:text-royal-300">
              Lifelong Academic Passport ({profiles.length} {profiles.length === 1 ? 'Linked Institution' : 'Linked Institutions'})
            </p>
            <p className="text-xs text-slate-500">
              Enrolled for a Master&apos;s, Ph.D., or new school with a different institutional email? Verify and merge it into this single account.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {profiles.map((prof: any, idx: number) => (
              <button
                key={prof.student?.id || idx}
                type="button"
                onClick={() => setSelectedProfileIdx(idx)}
                className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                  idx === selectedProfileIdx
                    ? 'bg-royal-600 text-white'
                    : 'bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-200'
                }`}
              >
                {prof.institution?.name} ({prof.student?.student_number})
              </button>
            ))}
            <button
              type="button"
              onClick={() => {
                setShowClaimPanel((v) => !v);
                setClaimSession(null);
              }}
              className="btn-secondary text-xs py-1.5 px-3"
            >
              <PlusCircle className="h-3.5 w-3.5 text-royal-600" />
              {showClaimPanel ? 'Cancel' : 'Link Another School / M.Sc. / Ph.D.'}
            </button>
          </div>
        </div>

        {(showClaimPanel || !activeProfile) && (
          <div className="pt-3 border-t border-slate-200 dark:border-slate-800">
            {!claimSession ? (
              <form onSubmit={handleInitiateClaim} className="grid sm:grid-cols-4 gap-2.5">
                <select
                  required
                  className="input text-xs"
                  value={claimForm.institution_id}
                  onChange={(e) => setClaimForm({ ...claimForm, institution_id: e.target.value })}
                >
                  <option value="">Select School / University</option>
                  {approvedInstitutions.map((inst: any) => (
                    <option key={inst.id} value={inst.id}>
                      {inst.name} ({inst.country})
                    </option>
                  ))}
                </select>
                <input
                  required
                  className="input text-xs font-mono uppercase"
                  placeholder="Matric / Admission ID"
                  value={claimForm.student_number}
                  onChange={(e) => setClaimForm({ ...claimForm, student_number: e.target.value })}
                />
                <input
                  required
                  type="email"
                  className="input text-xs"
                  placeholder="Email Registered at That School"
                  value={claimForm.school_email}
                  onChange={(e) => setClaimForm({ ...claimForm, school_email: e.target.value })}
                />
                <button type="submit" className="btn-primary text-xs">
                  Send 6-Digit Code
                </button>
              </form>
            ) : (
              <form onSubmit={handleConfirmClaim} className="space-y-2.5">
                <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                  <span className="text-slate-600 dark:text-slate-300">
                    Enter the 6-digit ownership code sent to <b>{claimSession.masked_email}</b> ({claimSession.institution_name}):
                  </span>
                  {claimSession.dev_verification_code && (
                    <span className="rounded bg-amber-500/15 px-2.5 py-1 font-mono font-bold text-amber-700 dark:text-amber-300">
                      Dev Code: {claimSession.dev_verification_code}
                    </span>
                  )}
                </div>
                <div className="flex flex-wrap gap-2">
                  <input
                    required
                    maxLength={6}
                    minLength={6}
                    className="input text-xs font-mono w-44 tracking-widest"
                    placeholder="6-digit code"
                    value={claimOtp}
                    onChange={(e) => setClaimOtp(e.target.value)}
                  />
                  <button type="submit" className="btn-primary text-xs">
                    Verify & Link Institution
                  </button>
                  <button type="button" onClick={() => setClaimSession(null)} className="btn-secondary text-xs">
                    Back
                  </button>
                </div>
              </form>
            )}
          </div>
        )}
      </div>

      {!activeProfile ? (
        <div className="card p-8 text-center">
          <h2 className="text-lg font-bold">No Institutional Student Record Linked Yet</h2>
          <p className="mt-2 text-sm text-slate-500">
            Use the form above to link an academic record registered under your school email, or wait for your institution to register your EduRec email.
          </p>
        </div>
      ) : (
        <>
          {activeTab === 'overview' && (
            <div className="space-y-6">
              <div className="card p-6 flex flex-wrap items-center justify-between gap-4">
                <div>
                  <p className="text-xs font-semibold uppercase tracking-wider text-royal-600 dark:text-royal-400">
                    {activeProfile.institution?.name}
                  </p>
                  <h2 className="text-2xl font-extrabold text-slate-900 dark:text-white mt-0.5">
                    {activeProfile.student?.full_name}
                  </h2>
                  <p className="text-sm text-slate-500">
                    ID: <span className="font-mono font-semibold">{activeProfile.student?.student_number}</span> •{' '}
                    {activeProfile.student?.programme || 'General Studies'} • Level {activeProfile.student?.current_level}
                  </p>
                </div>
                <StatusBadge status={activeProfile.student?.status || 'active'} />
              </div>

              <div className="grid gap-4 sm:grid-cols-3">
                <div className="card p-5">
                  <p className="text-xs font-semibold uppercase text-slate-500">Cumulative GPA (CGPA)</p>
                  <p className="mt-2 text-3xl font-extrabold text-royal-600 dark:text-royal-400">
                    {activeProfile.summary?.cgpa?.toFixed?.(2) ?? '0.00'}
                  </p>
                </div>
                <div className="card p-5">
                  <p className="text-xs font-semibold uppercase text-slate-500">Total Credits Earned</p>
                  <p className="mt-2 text-3xl font-extrabold text-slate-900 dark:text-white">
                    {activeProfile.summary?.total_credit_units ?? 0}
                  </p>
                </div>
                <div className="card p-5">
                  <p className="text-xs font-semibold uppercase text-slate-500">Academic Standing</p>
                  <p className="mt-2 text-base font-bold text-slate-900 dark:text-white">
                    {activeProfile.summary?.standing}
                  </p>
                </div>
              </div>

              <div className="card p-6">
                <h3 className="font-bold text-slate-900 dark:text-white flex items-center gap-2 mb-4">
                  <TrendingUp className="h-4 w-4 text-royal-600" /> Academic Performance Trend (GPA vs CGPA)
                </h3>
                <div className="h-64">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={activeProfile.trend || []}>
                      <CartesianGrid strokeDasharray="3 3" strokeOpacity={0.2} />
                      <XAxis dataKey="label" />
                      <YAxis domain={[0, 5]} />
                      <Tooltip />
                      <Line type="monotone" dataKey="gpa" stroke="#2563EB" strokeWidth={2.5} name="Semester GPA" />
                      <Line type="monotone" dataKey="cgpa" stroke="#10B981" strokeWidth={2.5} name="Cumulative GPA" />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              </div>
            </div>
          )}

          {activeTab === 'results' && (
            <div className="space-y-6">
              {(activeProfile.periods || []).map((p: any) => (
                <div key={`${p.session_id}-${p.period_id}`} className="card p-6">
                  <div className="flex items-center justify-between mb-4">
                    <h3 className="font-bold text-slate-900 dark:text-white">
                      {p.session_name} — {p.period_name}
                    </h3>
                    <span className="rounded-lg bg-royal-600/10 px-3 py-1 text-xs font-bold text-royal-700 dark:text-royal-300">
                      Period GPA: {p.gpa?.toFixed?.(2)}
                    </span>
                  </div>
                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-sm">
                      <thead className="text-xs uppercase text-slate-500 border-b border-slate-200 dark:border-slate-800">
                        <tr>
                          <th className="py-2">Code</th>
                          <th className="py-2">Course Title</th>
                          <th className="py-2">Units</th>
                          <th className="py-2">CA / Exam</th>
                          <th className="py-2">Total</th>
                          <th className="py-2">Grade</th>
                          <th className="py-2">Points</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                        {p.courses.map((c: any) => (
                          <tr key={c.result_id}>
                            <td className="py-2 font-mono font-semibold">{c.course_code}</td>
                            <td className="py-2">{c.course_title}</td>
                            <td className="py-2">{c.credit_units}</td>
                            <td className="py-2">{c.ca_score} / {c.exam_score}</td>
                            <td className="py-2 font-semibold">{c.total_score}</td>
                            <td className="py-2 font-bold text-royal-600 dark:text-royal-400">{c.grade}</td>
                            <td className="py-2">{c.grade_point}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              ))}
            </div>
          )}

          {activeTab === 'transcripts' && (
            <div className="space-y-6">
              <div className="card p-6 space-y-4">
                <h2 className="font-bold text-slate-900 dark:text-white">Request Signed Transcript or Transfer Statement</h2>
                <form
                  className="grid sm:grid-cols-3 gap-3"
                  onSubmit={async (e) => {
                    e.preventDefault();
                    try {
                      await apiRequest('/transcripts/requests', {
                        method: 'POST',
                        body: JSON.stringify({
                          student_id: activeProfile.student.id,
                          transcript_type: reqType,
                          delivery_method: reqType === 'transfer' && recipientOrgEmail ? 'institution_digital' : 'download',
                          recipient_name: recipientOrgName || undefined,
                          recipient_email: recipientOrgEmail || undefined,
                          purpose,
                        }),
                      });
                      qc.invalidateQueries({ queryKey: ['student-transcript-reqs'] });
                      notify(`${reqType === 'transfer' ? 'Official Transfer' : 'Official'} transcript request submitted to your institution.`);
                    } catch (err: any) {
                      notify(err.message);
                    }
                  }}
                >
                  <select className="input text-xs" value={reqType} onChange={(e) => setReqType(e.target.value)}>
                    <option value="official">Official Transcript</option>
                    <option value="transfer">Official Transfer Transcript (To Receiving School)</option>
                    <option value="unofficial">Unofficial Statement</option>
                    <option value="interim">Interim Transcript</option>
                    <option value="final">Final Graduation Transcript</option>
                    <option value="consolidated">Consolidated Record</option>
                  </select>
                  <input required className="input text-xs" value={purpose} onChange={(e) => setPurpose(e.target.value)} placeholder="Purpose or Evaluation Note" />
                  <button className="btn-primary text-xs">Submit Request</button>
                  {reqType === 'transfer' && (
                    <>
                      <input
                        className="input text-xs sm:col-span-2"
                        placeholder="Receiving Institution Name (e.g. University of Manchester)"
                        value={recipientOrgName}
                        onChange={(e) => setRecipientOrgName(e.target.value)}
                      />
                      <input
                        type="email"
                        className="input text-xs"
                        placeholder="Receiving Registry Email (optional)"
                        value={recipientOrgEmail}
                        onChange={(e) => setRecipientOrgEmail(e.target.value)}
                      />
                    </>
                  )}
                </form>
              </div>

              <div className="card p-6 overflow-x-auto">
                <h2 className="font-bold text-slate-900 dark:text-white mb-4">Issued Digital Credentials & Requests</h2>
                <table className="w-full text-left text-sm">
                  <thead className="text-xs uppercase text-slate-500 border-b border-slate-200 dark:border-slate-800">
                    <tr>
                      <th className="py-2">Type</th>
                      <th className="py-2">Purpose</th>
                      <th className="py-2">Status</th>
                      <th className="py-2">Verification Code</th>
                      <th className="py-2">Download</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                    {transcriptReqs.map((tr: any) => (
                      <tr key={tr.id}>
                        <td className="py-2.5 capitalize">{tr.transcript_type}</td>
                        <td className="py-2.5">{tr.purpose}</td>
                        <td className="py-2.5"><StatusBadge status={tr.status} /></td>
                        <td className="py-2.5 font-mono text-xs">{tr.verification_code || 'Pending Issuance'}</td>
                        <td className="py-2.5 flex items-center gap-2">
                          {tr.payment_status === 'pending' && (
                            <button
                              type="button"
                              onClick={async () => {
                                try {
                                  const res = await apiRequest(`/transcripts/requests/${tr.id}/pay`, {
                                    method: 'POST',
                                    body: JSON.stringify({}),
                                  });
                                  if (res.mode === 'live' && res.checkout_url) {
                                    window.location.href = res.checkout_url;
                                  } else {
                                    navigate(`/billing/checkout?provider=${res.provider}&ref=${res.provider_reference}`);
                                  }
                                } catch (err: any) {
                                  notify(err?.message || 'Unable to start transcript payment.');
                                }
                              }}
                              className="btn-primary text-xs py-1 px-2.5"
                            >
                              Pay {tr.currency} {tr.fee_amount}
                            </button>
                          )}
                          {tr.credential_id && (
                            <button
                              type="button"
                              onClick={() => openSignedCredentialPdf(tr.credential_id)}
                              className="btn-secondary text-xs py-1 px-2.5"
                            >
                              <Download className="h-3.5 w-3.5" /> Official PDF
                            </button>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {activeTab === 'shares' && (
            <div className="space-y-6">
              <div className="card p-6 space-y-4">
                <h2 className="font-bold text-slate-900 dark:text-white">Create Time-Limited Sharing Link</h2>
                {credentials.length === 0 ? (
                  <p className="text-sm text-slate-500">Request and receive an issued transcript first before generating share links.</p>
                ) : (
                  <form
                    className="flex flex-col sm:flex-row gap-3"
                    onSubmit={async (e) => {
                      e.preventDefault();
                      const res = await apiRequest('/shares', {
                        method: 'POST',
                        body: JSON.stringify({
                          credential_id: credentials[0].id,
                          recipient_org: shareRecipient || 'Authorized Recipient',
                          expires_in_hours: 72,
                        }),
                      });
                      setShareRecipient('');
                      qc.invalidateQueries({ queryKey: ['student-shares'] });
                      notify(`Share link created: ${res.share_url}`);
                    }}
                  >
                    <input className="input flex-1" placeholder="Recipient Organization (optional)" value={shareRecipient} onChange={(e) => setShareRecipient(e.target.value)} />
                    <button className="btn-primary shrink-0">Generate 72h Link</button>
                  </form>
                )}
              </div>
              <div className="card p-6 space-y-3">
                <h3 className="font-bold">Active Sharing Links ({shares.length})</h3>
                {shares.map((s: any) => (
                  <div key={s.id} className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-200 dark:border-slate-800 p-3 text-sm">
                    <div>
                      <p className="font-semibold">{s.recipient_org || 'General Link'}</p>
                      <p className="font-mono text-xs text-royal-600 dark:text-royal-400">/shared/{s.token}</p>
                      <p className="text-xs text-slate-500">Views: {s.view_count}{s.max_views ? ` / ${s.max_views}` : ''}</p>
                    </div>
                    {!s.is_revoked ? (
                      <button
                        type="button"
                        onClick={async () => {
                          await apiRequest(`/shares/${s.id}`, { method: 'DELETE' });
                          qc.invalidateQueries({ queryKey: ['student-shares'] });
                          notify('Share link revoked.');
                        }}
                        className="btn-secondary text-xs text-rose-600"
                      >
                        Revoke
                      </button>
                    ) : (
                      <StatusBadge status="revoked" />
                    )}
                  </div>
                ))}
              </div>
              {activeProfile?.status === 'graduated' && (
                <div className="card p-6 space-y-4">
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div>
                      <h3 className="font-bold text-slate-900 dark:text-white">
                        Graduated Quick-Check Verification PINs (e-PIN)
                      </h3>
                      <p className="text-xs text-slate-500">
                        Buy a 5-use verification PIN to share with employers or schools for instant verification on the Verify portal.
                      </p>
                    </div>
                    <button
                      type="button"
                      onClick={async () => {
                        try {
                          const res = await apiRequest('/student/verification-pins/purchase', {
                            method: 'POST',
                            body: JSON.stringify({
                              student_id: activeProfile.id,
                              max_uses: 5,
                            }),
                          });
                          qc.invalidateQueries({ queryKey: ['student-verification-pins'] });
                          if (res.mode === 'live' && res.checkout_url) {
                            window.location.href = res.checkout_url;
                          } else {
                            navigate(`/billing/checkout?provider=${res.provider}&ref=${res.provider_reference}`);
                          }
                        } catch (err: any) {
                          notify(err.message);
                        }
                      }}
                      className="btn-primary text-xs"
                    >
                      Buy Verification PIN (5 Uses)
                    </button>
                  </div>
                  {(pinData?.pins || []).length === 0 ? (
                    <p className="text-xs text-slate-500">No verification PINs purchased yet.</p>
                  ) : (
                    <div className="space-y-2">
                      {(pinData?.pins || []).map((pin: any) => (
                        <div
                          key={pin.id}
                          className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-200 dark:border-slate-800 p-3 text-sm"
                        >
                          <div>
                            <p className="font-mono font-bold text-royal-600 dark:text-royal-400">{pin.pin_code}</p>
                            <p className="text-xs text-slate-500">
                              Uses: {pin.uses_count} / {pin.max_uses} ({pin.remaining_uses} left) • {pin.currency} {pin.fee_amount}
                            </p>
                          </div>
                          <StatusBadge status={pin.is_active ? 'paid' : 'pending'} />
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </div>
          )}

          {activeTab === 'guardians' && (
            <div className="card p-6 space-y-5">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h2 className="font-bold text-slate-900 dark:text-white">Authorized Parents, Guardians & Sponsors</h2>
                  <p className="text-xs text-slate-500">Parents can only link using an authorization code you generate.</p>
                </div>
                <button
                  type="button"
                  onClick={async () => {
                    const res = await apiRequest('/student/guardians/invite', {
                      method: 'POST',
                      body: JSON.stringify({ student_id: activeProfile.student.id, relationship: 'parent' }),
                    });
                    qc.invalidateQueries({ queryKey: ['student-guardians'] });
                    notify(`Guardian Invite Code: ${res.invite_code}`);
                  }}
                  className="btn-primary"
                >
                  Generate Guardian Invite Code
                </button>
              </div>
              <div className="space-y-3">
                {guardians.map((g: any) => (
                  <div key={g.id} className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-200 dark:border-slate-800 p-3 text-sm">
                    <div>
                      <p className="font-semibold">{g.guardian_name || 'Pending Acceptance'}</p>
                      <p className="text-xs text-slate-500">Invite Code: <span className="font-mono font-bold">{g.invite_code}</span> • {g.relationship}</p>
                    </div>
                    <div className="flex items-center gap-2">
                      <StatusBadge status={g.status} />
                      {g.status !== 'revoked' && (
                        <button
                          type="button"
                          onClick={async () => {
                            await apiRequest(`/student/guardians/${g.id}`, { method: 'DELETE' });
                            qc.invalidateQueries({ queryKey: ['student-guardians'] });
                            notify('Guardian access revoked.');
                          }}
                          className="btn-secondary text-xs text-rose-600"
                        >
                          Revoke
                        </button>
                      )}
                    </div>
                  </div>
                ))}
              </div>
              {activeProfile?.status === 'graduated' && (
                <div className="card p-6 space-y-4">
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div>
                      <h3 className="font-bold text-slate-900 dark:text-white">
                        Graduated Quick-Check Verification PINs (e-PIN)
                      </h3>
                      <p className="text-xs text-slate-500">
                        Buy a 5-use verification PIN to share with employers or schools for instant verification on the Verify portal.
                      </p>
                    </div>
                    <button
                      type="button"
                      onClick={async () => {
                        try {
                          const res = await apiRequest('/student/verification-pins/purchase', {
                            method: 'POST',
                            body: JSON.stringify({
                              student_id: activeProfile.id,
                              max_uses: 5,
                            }),
                          });
                          qc.invalidateQueries({ queryKey: ['student-verification-pins'] });
                          if (res.mode === 'live' && res.checkout_url) {
                            window.location.href = res.checkout_url;
                          } else {
                            navigate(`/billing/checkout?provider=${res.provider}&ref=${res.provider_reference}`);
                          }
                        } catch (err: any) {
                          notify(err.message);
                        }
                      }}
                      className="btn-primary text-xs"
                    >
                      Buy Verification PIN (5 Uses)
                    </button>
                  </div>
                  {(pinData?.pins || []).length === 0 ? (
                    <p className="text-xs text-slate-500">No verification PINs purchased yet.</p>
                  ) : (
                    <div className="space-y-2">
                      {(pinData?.pins || []).map((pin: any) => (
                        <div
                          key={pin.id}
                          className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-200 dark:border-slate-800 p-3 text-sm"
                        >
                          <div>
                            <p className="font-mono font-bold text-royal-600 dark:text-royal-400">{pin.pin_code}</p>
                            <p className="text-xs text-slate-500">
                              Uses: {pin.uses_count} / {pin.max_uses} ({pin.remaining_uses} left) • {pin.currency} {pin.fee_amount}
                            </p>
                          </div>
                          <StatusBadge status={pin.is_active ? 'paid' : 'pending'} />
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </div>
          )}

          {activeTab === 'consents' && (
            <div className="card p-6 space-y-4">
              <h2 className="font-bold text-slate-900 dark:text-white">Employer & Third-Party Verification Requests</h2>
              {consents.length === 0 && <p className="text-sm text-slate-500">No external verification requests yet.</p>}
              {consents.map((c: any) => (
                <div key={c.id} className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-200 dark:border-slate-800 p-4 text-sm">
                  <div>
                    <p className="font-bold">{c.organization_name}</p>
                    <p className="text-xs text-slate-500">{c.purpose} • Ref: {c.document_ref}</p>
                  </div>
                  <div className="flex items-center gap-2">
                    <StatusBadge status={c.consent_status} />
                    {c.consent_status === 'pending_student' && (
                      <>
                        <button
                          type="button"
                          onClick={async () => {
                            await apiRequest(`/verifications/requests/${c.id}/consent`, { method: 'POST', body: JSON.stringify({ decision: 'approved' }) });
                            qc.invalidateQueries({ queryKey: ['student-consents'] });
                            notify('Consent granted.');
                          }}
                          className="btn-primary text-xs py-1 px-2.5"
                        >
                          Approve
                        </button>
                        <button
                          type="button"
                          onClick={async () => {
                            await apiRequest(`/verifications/requests/${c.id}/consent`, { method: 'POST', body: JSON.stringify({ decision: 'denied' }) });
                            qc.invalidateQueries({ queryKey: ['student-consents'] });
                            notify('Consent denied.');
                          }}
                          className="btn-secondary text-xs py-1 px-2.5 text-rose-600"
                        >
                          Deny
                        </button>
                      </>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}

          {activeTab === 'notifications' && (
            <div className="card p-6 space-y-3">
              <h2 className="font-bold text-slate-900 dark:text-white">Notifications</h2>
              {notifications.length === 0 && <p className="text-sm text-slate-500">All caught up.</p>}
              {notifications.map((n: any) => (
                <div key={n.id} className="flex items-start justify-between gap-3 rounded-lg border border-slate-200 dark:border-slate-800 p-3 text-sm">
                  <div>
                    <p className="font-semibold">{n.title}</p>
                    <p className="text-xs text-slate-500 mt-0.5">{n.message}</p>
                  </div>
                  {!n.is_read && (
                    <button
                      type="button"
                      onClick={async () => {
                        await apiRequest(`/notifications/${n.id}/read`, { method: 'POST' });
                        qc.invalidateQueries({ queryKey: ['notifications'] });
                      }}
                      className="text-xs font-semibold text-royal-600 hover:underline shrink-0"
                    >
                      Mark read
                    </button>
                  )}
                </div>
              ))}
            </div>
          )}
        </>
      )}

      {activeTab === 'settings' && <AccountSecurityPanel />}
    </DashboardShell>
  );
}
