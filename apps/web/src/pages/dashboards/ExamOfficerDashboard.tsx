import React, { useMemo, useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import {
  AlertTriangle,
  BarChart3,
  CheckCircle2,
  ClipboardCheck,
  FolderTree,
  GraduationCap,
  RotateCcw,
  Settings,
  ShieldAlert,
  Trophy,
} from 'lucide-react';
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { AccountSecurityPanel } from '../../components/AccountSecurityPanel';
import { DashboardShell, NavTab } from '../../components/DashboardShell';
import { InstitutionRecordsExplorer } from '../../components/InstitutionRecordsExplorer';
import { StatusBadge } from '../../components/StatusBadge';
import { useAuth } from '../../context/AuthContext';
import { apiRequest } from '../../lib/api';
import { formatHierarchyChain, getInstitutionStructure } from '../../lib/institutionStructure';

export function ExamOfficerDashboard() {
  const { user } = useAuth();
  const qc = useQueryClient();
  const [activeTab, setActiveTab] = useState('overview');
  const [focusedStudentId, setFocusedStudentId] = useState<string | null>(null);
  const [feedback, setFeedback] = useState('');

  const { data: institutions = [] } = useQuery<any[]>({
    queryKey: ['my-institutions'],
    queryFn: () => apiRequest('/institutions'),
  });
  const activeInst = institutions[0];
  const instId = activeInst?.id;
  const struct = useMemo(() => getInstitutionStructure(activeInst), [activeInst]);

  const tabs: NavTab[] = useMemo(
    () => [
      { id: 'overview', label: 'Exam Desk Overview', icon: BarChart3 },
      { id: 'review', label: 'Lecturer Submissions', icon: ClipboardCheck },
      { id: 'anomalies', label: 'Quality & Anomaly Audit', icon: ShieldAlert },
      { id: 'records', label: 'Departmental Records', icon: FolderTree },
      { id: 'students', label: `Students & ${struct.course_plural}`, icon: GraduationCap },
      { id: 'settings', label: 'Account & Security', icon: Settings },
    ],
    [struct.course_plural]
  );

  const { data: analytics } = useQuery<any>({
    queryKey: ['inst-analytics', instId],
    queryFn: () => apiRequest(`/analytics/institution/${instId}`),
    enabled: Boolean(instId),
  });
  const { data: faculties = [] } = useQuery<any[]>({
    queryKey: ['faculties', instId],
    queryFn: () => apiRequest(`/institutions/${instId}/academic/faculties`),
    enabled: Boolean(instId),
  });
  const { data: departments = [] } = useQuery<any[]>({
    queryKey: ['departments', instId],
    queryFn: () => apiRequest(`/institutions/${instId}/academic/departments`),
    enabled: Boolean(instId),
  });
  const { data: programmes = [] } = useQuery<any[]>({
    queryKey: ['programmes', instId],
    queryFn: () => apiRequest(`/institutions/${instId}/academic/programmes`),
    enabled: Boolean(instId),
  });
  const { data: courses = [] } = useQuery<any[]>({
    queryKey: ['courses', instId],
    queryFn: () => apiRequest(`/institutions/${instId}/academic/courses`),
    enabled: Boolean(instId),
  });
  const { data: sessions = [] } = useQuery<any[]>({
    queryKey: ['sessions', instId],
    queryFn: () => apiRequest(`/institutions/${instId}/academic/sessions`),
    enabled: Boolean(instId),
  });
  const { data: students = [] } = useQuery<any[]>({
    queryKey: ['students', instId],
    queryFn: () => apiRequest(`/institutions/${instId}/students`),
    enabled: Boolean(instId) && activeTab === 'students',
  });
  const { data: results = [] } = useQuery<any[]>({
    queryKey: ['results', instId],
    queryFn: () => apiRequest(`/institutions/${instId}/results`),
    enabled: Boolean(instId),
  });
  const { data: anomalies } = useQuery<any>({
    queryKey: ['result-anomalies', instId],
    queryFn: () => apiRequest(`/institutions/${instId}/results/anomalies`),
    enabled: Boolean(instId) && (activeTab === 'anomalies' || activeTab === 'overview'),
  });
  const { data: corrections = [] } = useQuery<any[]>({
    queryKey: ['result-corrections', instId],
    queryFn: () => apiRequest(`/institutions/${instId}/results/corrections`),
    enabled: Boolean(instId) && activeTab === 'anomalies',
  });

  // Filters for Review Queue
  const [filterFac, setFilterFac] = useState('');
  const [filterDept, setFilterDept] = useState('');
  const [filterCourse, setFilterCourse] = useState('');
  const [filterStage, setFilterStage] = useState('submitted');
  const [rejectingId, setRejectingId] = useState<string | null>(null);
  const [rejectReason, setRejectReason] = useState('Score discrepancy — please cross-check attendance and CA sheet');

  // Standings filter
  const allPeriods = useMemo(
    () => sessions.flatMap((s: any) => (s.periods || []).map((p: any) => ({ ...p, session_id: s.id, label: `${s.name} — ${p.name}` }))),
    [sessions]
  );
  const [standingPeriodId, setStandingPeriodId] = useState('');
  const activePeriod = allPeriods.find((p: any) => p.id === standingPeriodId) || allPeriods[0];

  const { data: standings = [] } = useQuery<any[]>({
    queryKey: ['eo-standings', instId, activePeriod?.session_id, activePeriod?.id],
    queryFn: () =>
      apiRequest(`/institutions/${instId}/results/class-standings?session_id=${activePeriod.session_id}&period_id=${activePeriod.id}`),
    enabled: Boolean(instId && activeTab === 'anomalies' && activePeriod?.session_id && activePeriod?.id),
  });

  const notify = (msg: string) => {
    setFeedback(msg);
    setTimeout(() => setFeedback(''), 5000);
  };

  if (!activeInst) {
    return (
      <DashboardShell portalTitle="Examination Officer Portal" tabs={tabs} activeTab={activeTab} onTabChange={setActiveTab}>
        <div className="card p-10 text-center max-w-xl mx-auto">
          <h2 className="text-xl font-bold text-slate-900 dark:text-white">No Institutional Assignment</h2>
          <p className="mt-2 text-sm text-slate-500">
            Contact your Institution Administrator to assign your account as an Examination Officer.
          </p>
        </div>
      </DashboardShell>
    );
  }

  const submittedCount = results.filter((r: any) => r.status === 'submitted').length;
  const approvedByEoCount = results.filter((r: any) => r.status === 'exam_officer_approved').length;
  const returnedCount = results.filter((r: any) => r.status === 'rejected').length;
  const anomalyTotal =
    (anomalies?.missing_scores_count || 0) +
    (anomalies?.suspicious_entries_count || 0) +
    (anomalies?.unverified_historical_count || 0);

  const filteredQueue = results.filter((r: any) => {
    if (filterStage && r.status !== filterStage) return false;
    if (filterFac && r.faculty_id !== filterFac) return false;
    if (filterDept && r.department_id !== filterDept) return false;
    if (filterCourse && r.course_id !== filterCourse) return false;
    return true;
  });

  const handleSingleReview = async (resultId: string, decision: 'approve' | 'reject', reason?: string) => {
    try {
      await apiRequest(`/institutions/${instId}/results/${resultId}/review`, {
        method: 'POST',
        body: JSON.stringify({ decision, reason }),
      });
      setRejectingId(null);
      qc.invalidateQueries({ queryKey: ['results', instId] });
      qc.invalidateQueries({ queryKey: ['inst-analytics', instId] });
      qc.invalidateQueries({ queryKey: ['inst-hierarchy', instId] });
      notify(
        decision === 'approve'
          ? 'Result verified by Examination Officer and forwarded to Registrar / Admin.'
          : 'Result returned to Lecturer with review notes.'
      );
    } catch (err: any) {
      notify(err.message);
    }
  };

  const handleBatchApproveVisible = async () => {
    const ids = filteredQueue.filter((r: any) => r.status === 'submitted').map((r: any) => r.id);
    if (ids.length === 0) return;
    try {
      const res = await apiRequest(`/institutions/${instId}/results/review-batch`, {
        method: 'POST',
        body: JSON.stringify({ result_ids: ids, decision: 'approve' }),
      });
      qc.invalidateQueries({ queryKey: ['results', instId] });
      qc.invalidateQueries({ queryKey: ['inst-analytics', instId] });
      qc.invalidateQueries({ queryKey: ['inst-hierarchy', instId] });
      notify(`Approved and forwarded ${res.processed_count} results to Registrar / Admin.`);
    } catch (err: any) {
      notify(err.message);
    }
  };

  return (
    <DashboardShell
      portalTitle={`${activeInst.name} • Exam Office`}
      tabs={tabs}
      activeTab={activeTab}
      onTabChange={(tab) => {
        if (tab !== 'records') setFocusedStudentId(null);
        setActiveTab(tab);
      }}
    >
      {/* Role Banner */}
      <div className="mb-5 rounded-xl border border-amber-500/30 bg-amber-500/10 px-4 py-3 flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="text-xs font-extrabold uppercase tracking-wider text-amber-800 dark:text-amber-300">
            Examination Officer Portal — Mid-Tier Academic Quality & Moderation
          </p>
          <p className="text-xs text-slate-600 dark:text-slate-300 mt-0.5">
            Workflow Chain: <b>Lecturer Submits Scores</b> → <b className="text-amber-700 dark:text-amber-300">Examination Officer Verifies & Moderates</b> → <b>Registrar / Institution Admin Approves & Publishes</b>
          </p>
        </div>
        <span className="text-xs font-semibold text-slate-500">
          {formatHierarchyChain(struct).slice(0, 3).join(' → ')}
        </span>
      </div>

      {feedback && (
        <div className="mb-5 rounded-lg border border-royal-500/30 bg-royal-500/10 px-4 py-3 text-sm font-medium text-royal-700 dark:text-royal-300">
          {feedback}
        </div>
      )}

      {activeTab === 'overview' && (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="card p-5 border-amber-500/40">
              <p className="text-xs font-semibold uppercase text-amber-600 dark:text-amber-400">Awaiting My Review</p>
              <p className="mt-2 text-3xl font-extrabold text-slate-900 dark:text-white">{submittedCount}</p>
              <p className="mt-1 text-[11px] text-slate-500">Submitted by lecturers</p>
            </div>
            <div className="card p-5">
              <p className="text-xs font-semibold uppercase text-slate-500">Forwarded to Registrar</p>
              <p className="mt-2 text-3xl font-extrabold text-royal-600 dark:text-royal-400">{approvedByEoCount}</p>
              <p className="mt-1 text-[11px] text-slate-500">Exam Officer approved</p>
            </div>
            <div className="card p-5">
              <p className="text-xs font-semibold uppercase text-slate-500">Returned to Lecturers</p>
              <p className="mt-2 text-3xl font-extrabold text-rose-600">{returnedCount}</p>
              <p className="mt-1 text-[11px] text-slate-500">Flagged for score revision</p>
            </div>
            <div className="card p-5">
              <p className="text-xs font-semibold uppercase text-slate-500">Quality Alerts / Anomalies</p>
              <p className="mt-2 text-3xl font-extrabold text-slate-900 dark:text-white">{anomalyTotal}</p>
              <p className="mt-1 text-[11px] text-slate-500">Missing or boundary scores</p>
            </div>
          </div>

          <div className="card p-6 flex flex-wrap items-center justify-between gap-4">
            <div>
              <h2 className="text-base font-bold text-slate-900 dark:text-white">
                Moderation Queue ({submittedCount} Pending Lecturer Submissions)
              </h2>
              <p className="text-xs text-slate-500 mt-1">
                Inspect CA & examination scores by {struct.division_singular.toLowerCase()} and {struct.subdivision_singular.toLowerCase()}, approve valid sheets for the Registrar, or return discrepancies to the Lecturer.
              </p>
            </div>
            <button type="button" onClick={() => setActiveTab('review')} className="btn-primary text-xs">
              <ClipboardCheck className="h-4 w-4" /> Open Submissions Queue
            </button>
          </div>

          <div className="card p-6">
            <h2 className="text-base font-bold text-slate-900 dark:text-white mb-4">Institutional Grade Distribution (Published)</h2>
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={analytics?.grade_distribution || []}>
                  <CartesianGrid strokeDasharray="3 3" strokeOpacity={0.2} />
                  <XAxis dataKey="grade" />
                  <YAxis allowDecimals={false} />
                  <Tooltip />
                  <Bar dataKey="count" fill="#2563EB" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>
      )}

      {activeTab === 'review' && (
        <div className="space-y-5">
          <div className="card p-5 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="font-bold text-slate-900 dark:text-white">
                  Lecturer Score Submissions & Moderation Queue ({filteredQueue.length})
                </h2>
                <p className="text-xs text-slate-500">
                  Note: Examination Officers verify and moderate scores, but final publication to students is reserved for the Registrar / Institution Admin.
                </p>
              </div>
              {filterStage === 'submitted' && filteredQueue.length > 0 && (
                <button type="button" onClick={handleBatchApproveVisible} className="btn-primary text-xs">
                  <CheckCircle2 className="h-4 w-4" /> Batch Approve All {filteredQueue.length} Submitted
                </button>
              )}
            </div>

            <div className="grid sm:grid-cols-4 gap-2.5 pt-2 border-t border-slate-100 dark:border-slate-800">
              {struct.use_faculties && (
                <select className="input text-xs" value={filterFac} onChange={(e) => { setFilterFac(e.target.value); setFilterDept(''); }}>
                  <option value="">All {struct.division_plural}</option>
                  {faculties.map((f: any) => (
                    <option key={f.id} value={f.id}>{f.code} — {f.name}</option>
                  ))}
                </select>
              )}
              {struct.use_departments && (
                <select className="input text-xs" value={filterDept} onChange={(e) => setFilterDept(e.target.value)}>
                  <option value="">All {struct.subdivision_plural}</option>
                  {departments
                    .filter((d: any) => !filterFac || d.faculty_id === filterFac)
                    .map((d: any) => (
                      <option key={d.id} value={d.id}>{d.code} — {d.name}</option>
                    ))}
                </select>
              )}
              <select className="input text-xs" value={filterCourse} onChange={(e) => setFilterCourse(e.target.value)}>
                <option value="">All {struct.course_plural}</option>
                {courses
                  .filter((c: any) => !filterDept || c.department_id === filterDept)
                  .map((c: any) => (
                    <option key={c.id} value={c.id}>{c.code} — {c.title}</option>
                  ))}
              </select>
              <select className="input text-xs" value={filterStage} onChange={(e) => setFilterStage(e.target.value)}>
                <option value="submitted">Awaiting My Review (Submitted)</option>
                <option value="exam_officer_approved">Approved by Exam Officer</option>
                <option value="rejected">Returned to Lecturer</option>
                <option value="published">Published (Read-Only)</option>
                <option value="">All Workflow Stages</option>
              </select>
            </div>
          </div>

          <div className="card p-6 overflow-x-auto">
            {filteredQueue.length === 0 ? (
              <p className="text-sm text-slate-500">No result entries match the selected filter stage.</p>
            ) : (
              <table className="w-full text-left text-sm">
                <thead className="text-xs uppercase text-slate-500 border-b border-slate-200 dark:border-slate-800">
                  <tr>
                    <th className="py-2">Student</th>
                    <th className="py-2">{struct.subdivision_singular}</th>
                    <th className="py-2">{struct.course_singular}</th>
                    <th className="py-2">CA / Exam</th>
                    <th className="py-2">Total (Grade)</th>
                    <th className="py-2">Status</th>
                    <th className="py-2">Moderation Decision</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                  {filteredQueue.map((r: any) => {
                    const dept = departments.find((d: any) => d.id === r.department_id);
                    return (
                      <React.Fragment key={r.id}>
                        <tr>
                          <td className="py-2.5">
                            <button
                              type="button"
                              onClick={() => {
                                setFocusedStudentId(r.student_id);
                                setActiveTab('records');
                              }}
                              className="font-medium hover:text-royal-600 text-left"
                            >
                              {r.student_name} <span className="text-xs text-slate-400">({r.student_number})</span>
                            </button>
                          </td>
                          <td className="py-2.5 text-xs text-slate-500">{dept?.code || '—'}</td>
                          <td className="py-2.5 font-mono text-xs">{r.course_code} — {r.course_title}</td>
                          <td className="py-2.5">{r.ca_score} / {r.exam_score}</td>
                          <td className="py-2.5 font-bold">{r.total_score} ({r.grade})</td>
                          <td className="py-2.5"><StatusBadge status={r.status} /></td>
                          <td className="py-2.5">
                            {r.status === 'submitted' ? (
                              <div className="flex flex-wrap gap-1.5">
                                <button
                                  type="button"
                                  onClick={() => handleSingleReview(r.id, 'approve')}
                                  className="btn-primary text-xs py-1 px-2.5"
                                >
                                  <CheckCircle2 className="h-3.5 w-3.5" /> Verify & Forward
                                </button>
                                <button
                                  type="button"
                                  onClick={() => setRejectingId(rejectingId === r.id ? null : r.id)}
                                  className="btn-secondary text-xs py-1 px-2.5 text-rose-600"
                                >
                                  <RotateCcw className="h-3.5 w-3.5" /> Return to Lecturer
                                </button>
                              </div>
                            ) : (
                              <span className="text-xs text-slate-400">
                                {r.status === 'exam_officer_approved'
                                  ? 'Awaiting Registrar / Admin Publish'
                                  : r.rejection_reason || 'Locked'}
                              </span>
                            )}
                          </td>
                        </tr>
                        {rejectingId === r.id && (
                          <tr className="bg-rose-50/60 dark:bg-rose-950/20">
                            <td colSpan={7} className="p-3">
                              <form
                                className="flex flex-col sm:flex-row gap-2 items-center"
                                onSubmit={(e) => {
                                  e.preventDefault();
                                  handleSingleReview(r.id, 'reject', rejectReason);
                                }}
                              >
                                <input
                                  required
                                  className="input text-xs flex-1"
                                  value={rejectReason}
                                  onChange={(e) => setRejectReason(e.target.value)}
                                  placeholder="Reason for returning to lecturer..."
                                />
                                <button type="submit" className="btn-primary bg-rose-600 hover:bg-rose-700 text-xs shrink-0">
                                  Confirm Return
                                </button>
                              </form>
                            </td>
                          </tr>
                        )}
                      </React.Fragment>
                    );
                  })}
                </tbody>
              </table>
            )}
          </div>
        </div>
      )}

      {activeTab === 'anomalies' && (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-3">
            <div className="card p-5">
              <p className="text-xs font-semibold uppercase text-slate-500">Missing Registered Scores</p>
              <p className="mt-2 text-2xl font-extrabold text-amber-600">{anomalies?.missing_scores_count ?? 0}</p>
            </div>
            <div className="card p-5">
              <p className="text-xs font-semibold uppercase text-slate-500">Boundary Score Alerts (0 or 100)</p>
              <p className="mt-2 text-2xl font-extrabold text-rose-600">{anomalies?.suspicious_entries_count ?? 0}</p>
            </div>
            <div className="card p-5">
              <p className="text-xs font-semibold uppercase text-slate-500">Unverified Historical Imports</p>
              <p className="mt-2 text-2xl font-extrabold text-slate-900 dark:text-white">
                {anomalies?.unverified_historical_count ?? 0}
              </p>
            </div>
          </div>

          {(anomalies?.suspicious_entries || []).length > 0 && (
            <div className="card p-6 space-y-3 border-amber-500/30">
              <h3 className="font-bold text-sm flex items-center gap-2 text-amber-700 dark:text-amber-300">
                <AlertTriangle className="h-4 w-4" /> Flagged Extreme Score Entries
              </h3>
              <ul className="divide-y divide-slate-200 dark:divide-slate-800 text-xs">
                {anomalies.suspicious_entries.map((s: any) => (
                  <li key={s.result_id} className="py-2 flex justify-between">
                    <span>Result ID: <code>{s.result_id.slice(0, 8)}</code> — Total: <b>{s.total_score}</b></span>
                    <span className="text-rose-600 font-semibold">{s.reason}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {/* Ranked Standings Audit */}
          <div className="card p-6 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="font-bold text-slate-900 dark:text-white flex items-center gap-2">
                <Trophy className="h-4 w-4 text-amber-500" /> Broadsheet & Ranked Standings Check
              </h3>
              {allPeriods.length > 0 && (
                <select className="input w-auto text-xs" value={activePeriod?.id || ''} onChange={(e) => setStandingPeriodId(e.target.value)}>
                  {allPeriods.map((p: any) => (
                    <option key={p.id} value={p.id}>{p.label}</option>
                  ))}
                </select>
              )}
            </div>
            {standings.length === 0 ? (
              <p className="text-xs text-slate-500">No published broadsheet standings for this period yet.</p>
            ) : (
              <table className="w-full text-left text-xs">
                <thead className="uppercase text-slate-500 border-b border-slate-200 dark:border-slate-800">
                  <tr>
                    <th className="py-2">Rank</th>
                    <th className="py-2">{struct.student_id_label}</th>
                    <th className="py-2">Student Name</th>
                    <th className="py-2">{struct.course_plural}</th>
                    <th className="py-2">Average Score</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                  {standings.map((row: any) => (
                    <tr key={row.student_id}>
                      <td className="py-2 font-bold text-amber-600">#{row.position}</td>
                      <td className="py-2 font-mono">{row.student_number}</td>
                      <td className="py-2 font-semibold">{row.full_name}</td>
                      <td className="py-2">{row.subjects_taken}</td>
                      <td className="py-2 font-bold">{row.average_score}%</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>

          {/* Formal Result Correction Requests Log */}
          <div className="card p-6 space-y-3">
            <h3 className="font-bold text-slate-900 dark:text-white text-sm">
              Formal Post-Publication Result Correction Log ({corrections.length})
            </h3>
            {corrections.length === 0 ? (
              <p className="text-xs text-slate-500">No post-publication correction requests submitted.</p>
            ) : (
              <table className="w-full text-left text-xs">
                <thead className="uppercase text-slate-500 border-b border-slate-200 dark:border-slate-800">
                  <tr>
                    <th className="py-2">Student / {struct.course_singular}</th>
                    <th className="py-2">Previous → Proposed</th>
                    <th className="py-2">Justification</th>
                    <th className="py-2">Registrar Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                  {corrections.map((c: any) => (
                    <tr key={c.id}>
                      <td className="py-2 font-medium">{c.student_name} • <span className="font-mono">{c.course_code}</span></td>
                      <td className="py-2">
                        {c.previous?.total_score} → <b>{c.proposed?.total_score}</b>
                      </td>
                      <td className="py-2 text-slate-500">{c.justification}</td>
                      <td className="py-2"><StatusBadge status={c.status} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        </div>
      )}

      {activeTab === 'records' && (
        <InstitutionRecordsExplorer
          instId={instId}
          instName={activeInst.name}
          userRole={user?.role}
          struct={struct}
          faculties={faculties}
          departments={departments}
          programmes={programmes}
          sessions={sessions}
          externalStudentId={focusedStudentId}
          onClearExternalStudent={() => setFocusedStudentId(null)}
          onNotify={notify}
        />
      )}

      {activeTab === 'students' && (
        <div className="space-y-6">
          <div className="card p-6 overflow-x-auto">
            <h2 className="font-bold text-slate-900 dark:text-white mb-4">
              Institutional {struct.course_plural} & Assigned Lecturers ({courses.length})
            </h2>
            <table className="w-full text-left text-sm">
              <thead className="text-xs uppercase text-slate-500 border-b border-slate-200 dark:border-slate-800">
                <tr>
                  <th className="py-2">Code</th>
                  <th className="py-2">{struct.course_singular} Title</th>
                  <th className="py-2">{struct.subdivision_singular}</th>
                  <th className="py-2">{struct.level_singular}</th>
                  <th className="py-2">Assigned Lecturer / Teacher</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                {courses.map((c: any) => {
                  const dept = departments.find((d: any) => d.id === c.department_id);
                  return (
                    <tr key={c.id}>
                      <td className="py-2 font-mono font-semibold">{c.code}</td>
                      <td className="py-2">{c.title}</td>
                      <td className="py-2 text-xs text-slate-500">{dept ? `${dept.code} — ${dept.name}` : '—'}</td>
                      <td className="py-2 text-xs">{c.level}</td>
                      <td className="py-2 text-xs font-medium">{c.lecturer_name || <span className="text-amber-600">Unassigned</span>}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          <div className="card p-6 overflow-x-auto">
            <h2 className="font-bold text-slate-900 dark:text-white mb-4">Student Registry ({students.length})</h2>
            <table className="w-full text-left text-sm">
              <thead className="text-xs uppercase text-slate-500 border-b border-slate-200 dark:border-slate-800">
                <tr>
                  <th className="py-2">{struct.student_id_label}</th>
                  <th className="py-2">Full Name</th>
                  <th className="py-2">{struct.division_singular} / {struct.subdivision_singular}</th>
                  <th className="py-2">{struct.level_singular}</th>
                  <th className="py-2">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                {students.map((s: any) => (
                  <tr key={s.id}>
                    <td className="py-2 font-mono text-xs font-semibold">{s.student_number}</td>
                    <td className="py-2">{s.full_name}</td>
                    <td className="py-2 text-xs text-slate-500">
                      {[s.faculty_code, s.department_name || s.department_code].filter(Boolean).join(' › ') || 'Unassigned'}
                    </td>
                    <td className="py-2 text-xs">{s.current_level}</td>
                    <td className="py-2"><StatusBadge status={s.status} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {activeTab === 'settings' && <AccountSecurityPanel institutionId={instId} />}
    </DashboardShell>
  );
}
