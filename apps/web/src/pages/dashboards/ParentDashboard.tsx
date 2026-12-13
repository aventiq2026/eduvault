import { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Award, Bell, Link2, Settings, Users } from 'lucide-react';
import { AccountSecurityPanel } from '../../components/AccountSecurityPanel';
import { DashboardShell, NavTab } from '../../components/DashboardShell';
import { StatusBadge } from '../../components/StatusBadge';
import { apiRequest } from '../../lib/api';

const TABS: NavTab[] = [
  { id: 'wards', label: 'My Authorized Wards', icon: Users },
  { id: 'link', label: 'Link a Student', icon: Link2 },
  { id: 'notifications', label: 'Notifications', icon: Bell },
  { id: 'settings', label: 'Security & Settings', icon: Settings },
];

export function ParentDashboard() {
  const qc = useQueryClient();
  const [activeTab, setActiveTab] = useState('wards');
  const [inviteCode, setInviteCode] = useState('');
  const [feedback, setFeedback] = useState('');

  const { data: wards = [] } = useQuery<any[]>({
    queryKey: ['guardian-wards'],
    queryFn: () => apiRequest('/guardian/wards'),
  });
  const { data: notifications = [] } = useQuery<any[]>({
    queryKey: ['notifications'],
    queryFn: () => apiRequest('/notifications'),
  });

  const handleLink = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest('/guardian/link', { method: 'POST', body: JSON.stringify({ invite_code: inviteCode }) });
      setInviteCode('');
      qc.invalidateQueries({ queryKey: ['guardian-wards'] });
      setFeedback('Ward linked successfully! Authorized results are now visible.');
      setActiveTab('wards');
    } catch (err: any) {
      setFeedback(err.message);
    }
  };

  return (
    <DashboardShell portalTitle="Parent & Guardian Portal" tabs={TABS} activeTab={activeTab} onTabChange={setActiveTab}>
      {feedback && (
        <div className="mb-5 rounded-lg border border-royal-500/30 bg-royal-500/10 px-4 py-3 text-sm text-royal-700 dark:text-royal-300">
          {feedback}
        </div>
      )}

      {activeTab === 'wards' && (
        <div className="space-y-6">
          {wards.length === 0 ? (
            <div className="card p-8 text-center">
              <Award className="h-10 w-10 text-royal-600 mx-auto mb-3" />
              <h2 className="text-lg font-bold">No Authorized Wards Linked</h2>
              <p className="mt-1 text-sm text-slate-500">
                Ask your student to generate a Guardian Authorization Code in their EDUVAULT portal, then link them securely.
              </p>
              <button type="button" onClick={() => setActiveTab('link')} className="btn-primary mt-5">
                Link Using Invite Code
              </button>
            </div>
          ) : (
            wards.map((w: any) => (
              <div key={w.link_id} className="card p-6 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 dark:border-slate-800 pb-4">
                  <div>
                    <p className="text-xs font-semibold uppercase text-royal-600">{w.institution?.name}</p>
                    <h3 className="text-xl font-extrabold">{w.student?.full_name}</h3>
                    <p className="text-xs text-slate-500">
                      ID: {w.student?.student_number} • {w.student?.programme} • Level {w.student?.current_level}
                    </p>
                  </div>
                  <div className="text-right">
                    <p className="text-xs text-slate-500">Cumulative GPA</p>
                    <p className="text-2xl font-extrabold text-royal-600">{w.summary?.cgpa?.toFixed?.(2) ?? '0.00'}</p>
                    <StatusBadge status={w.summary?.standing || 'Active'} />
                  </div>
                </div>

                {(w.periods || []).map((p: any) => (
                  <div key={`${p.session_id}-${p.period_id}`}>
                    <p className="text-sm font-bold mb-2">
                      {p.session_name} — {p.period_name} (GPA: {p.gpa?.toFixed?.(2)})
                    </p>
                    <div className="overflow-x-auto">
                      <table className="w-full text-left text-xs sm:text-sm">
                        <thead className="text-xs uppercase text-slate-500 border-b border-slate-200 dark:border-slate-800">
                          <tr>
                            <th className="py-1.5">Course</th>
                            <th className="py-1.5">Title</th>
                            <th className="py-1.5">Total</th>
                            <th className="py-1.5">Grade</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                          {p.courses.map((c: any) => (
                            <tr key={c.result_id}>
                              <td className="py-1.5 font-mono font-semibold">{c.course_code}</td>
                              <td className="py-1.5">{c.course_title}</td>
                              <td className="py-1.5">{c.total_score}</td>
                              <td className="py-1.5 font-bold text-royal-600">{c.grade}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </div>
                ))}
              </div>
            ))
          )}
        </div>
      )}

      {activeTab === 'link' && (
        <div className="card p-6 max-w-lg">
          <h2 className="font-bold text-lg">Link to Student via Verified Invite Code</h2>
          <p className="mt-1 text-xs text-slate-500">
            For student privacy and legal compliance, guardians must enter a student-generated authorization code.
          </p>
          <form onSubmit={handleLink} className="mt-4 flex gap-3">
            <input
              required
              value={inviteCode}
              onChange={(e) => setInviteCode(e.target.value)}
              placeholder="e.g. GRD-DEMO2026"
              className="input uppercase font-mono"
            />
            <button className="btn-primary shrink-0">Authorize Link</button>
          </form>
        </div>
      )}

      {activeTab === 'notifications' && (
        <div className="card p-6 space-y-3">
          <h2 className="font-bold">Notifications</h2>
          {notifications.length === 0 && <p className="text-sm text-slate-500">No notifications yet.</p>}
          {notifications.map((n: any) => (
            <div key={n.id} className="rounded-lg border border-slate-200 dark:border-slate-800 p-3 text-sm">
              <p className="font-semibold">{n.title}</p>
              <p className="text-xs text-slate-500">{n.message}</p>
            </div>
          ))}
        </div>
      )}

      {activeTab === 'settings' && <AccountSecurityPanel />}
    </DashboardShell>
  );
}
