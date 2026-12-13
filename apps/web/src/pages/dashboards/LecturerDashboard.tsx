import React, { useMemo, useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import {
  AlertCircle,
  BarChart3,
  BookOpen,
  ClipboardEdit,
  Download,
  FilePenLine,
  Send,
  Settings,
  Upload,
} from 'lucide-react';
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { AccountSecurityPanel } from '../../components/AccountSecurityPanel';
import { DashboardShell, NavTab } from '../../components/DashboardShell';
import { StatusBadge } from '../../components/StatusBadge';
import { apiRequest, getAccessToken } from '../../lib/api';
import { getInstitutionStructure } from '../../lib/institutionStructure';

export function LecturerDashboard() {
  const qc = useQueryClient();
  const [activeTab, setActiveTab] = useState('overview');
  const [feedback, setFeedback] = useState('');

  const { data: institutions = [] } = useQuery<any[]>({
    queryKey: ['my-institutions'],
    queryFn: () => apiRequest('/institutions'),
  });
  const activeInst = institutions[0];
  const instId = activeInst?.id;
  const struct = useMemo(() => getInstitutionStructure(activeInst), [activeInst]);
  const isSchoolTeacher = activeInst?.category === 'Secondary School';
  const roleLabel = isSchoolTeacher ? 'Subject Teacher' : 'Course Lecturer';

  const tabs: NavTab[] = useMemo(
    () => [
      { id: 'overview', label: 'My Teaching Desk', icon: BarChart3 },
      { id: 'courses', label: `Assigned ${struct.course_plural}`, icon: BookOpen },
      { id: 'entry', label: 'Score Entry & Upload', icon: ClipboardEdit },
      { id: 'submissions', label: 'Submitted & Corrections', icon: FilePenLine },
      { id: 'settings', label: 'Account & Security', icon: Settings },
    ],
    [struct.course_plural]
  );

  const { data: departments = [] } = useQuery<any[]>({
    queryKey: ['departments', instId],
    queryFn: () => apiRequest(`/institutions/${instId}/academic/departments`),
    enabled: Boolean(instId),
  });
  const { data: myCourses = [] } = useQuery<any[]>({
    queryKey: ['courses', instId],
    queryFn: () => apiRequest(`/institutions/${instId}/academic/courses`),
    enabled: Boolean(instId),
  });
  const { data: sessions = [] } = useQuery<any[]>({
    queryKey: ['sessions', instId],
    queryFn: () => apiRequest(`/institutions/${instId}/academic/sessions`),
    enabled: Boolean(instId),
  });
  const { data: myStudents = [] } = useQuery<any[]>({
    queryKey: ['students', instId],
    queryFn: () => apiRequest(`/institutions/${instId}/students`),
    enabled: Boolean(instId),
  });
  const { data: myResults = [] } = useQuery<any[]>({
    queryKey: ['results', instId],
    queryFn: () => apiRequest(`/institutions/${instId}/results`),
    enabled: Boolean(instId),
  });
  const { data: myCorrections = [] } = useQuery<any[]>({
    queryKey: ['lecturer-corrections', instId],
    queryFn: () => apiRequest(`/institutions/${instId}/results/corrections`),
    enabled: Boolean(instId) && activeTab === 'submissions',
  });

  // Score entry states
  const [scoreForm, setScoreForm] = useState({
    course_id: '',
    period_id: '',
    student_id: '',
    ca_score: '25',
    exam_score: '60',
    teacher_comment: '',
  });
  const [bulkCourseId, setBulkCourseId] = useState('');
  const [bulkPeriodId, setBulkPeriodId] = useState('');

  // Correction modal/inline state
  const [correctingResult, setCorrectingResult] = useState<any | null>(null);
  const [corrForm, setCorrForm] = useState({ proposed_ca_score: '', proposed_exam_score: '', justification: '' });

  // Selected course filter for roster inspection
  const [selectedRosterCourseId, setSelectedRosterCourseId] = useState<string>('');

  const notify = (msg: string) => {
    setFeedback(msg);
    setTimeout(() => setFeedback(''), 5000);
  };

  if (!activeInst) {
    return (
      <DashboardShell portalTitle={`${roleLabel} Portal`} tabs={tabs} activeTab={activeTab} onTabChange={setActiveTab}>
        <div className="card p-10 text-center max-w-xl mx-auto">
          <h2 className="text-xl font-bold text-slate-900 dark:text-white">No Institutional Assignment</h2>
          <p className="mt-2 text-sm text-slate-500">
            Your account is not yet linked to an institution. Contact your Institution Administrator.
          </p>
        </div>
      </DashboardShell>
    );
  }

  const allPeriods = sessions.flatMap((s: any) =>
    (s.periods || []).map((p: any) => ({ ...p, session_id: s.id, label: `${s.name} — ${p.name}` }))
  );

  const drafts = myResults.filter((r: any) => r.status === 'draft');
  const returnedByEo = myResults.filter((r: any) => r.status === 'rejected');
  const editableEntries = myResults.filter((r: any) => r.status === 'draft' || r.status === 'rejected');
  const inReviewEntries = myResults.filter((r: any) =>
    ['submitted', 'exam_officer_approved', 'registrar_approved'].includes(r.status)
  );
  const publishedEntries = myResults.filter((r: any) => r.status === 'published');

  const gradeChartData = useMemo(() => {
    const counts: Record<string, number> = {};
    for (const r of myResults) {
      if (r.grade) counts[r.grade] = (counts[r.grade] || 0) + 1;
    }
    return Object.entries(counts).map(([grade, count]) => ({ grade, count }));
  }, [myResults]);

  const selectedScoreCourse = myCourses.find((c: any) => c.id === scoreForm.course_id);
  const eligibleStudentsForSelectedCourse = myStudents.filter((s: any) => {
    if (!selectedScoreCourse) return true;
    if (selectedScoreCourse.department_id && s.department_id && s.department_id !== selectedScoreCourse.department_id) {
      return false;
    }
    return true;
  });

  const downloadScoreTemplate = async () => {
    const res = await fetch(`/api/v1/institutions/${instId}/results/import/template`, {
      headers: { Authorization: `Bearer ${getAccessToken()}` },
    });
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'eduvault_scores_template.csv';
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleBulkScoreUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const cId = bulkCourseId || myCourses[0]?.id;
    const per = allPeriods.find((p: any) => p.id === bulkPeriodId) || allPeriods[0];
    if (!cId || !per) {
      notify(`Select an assigned ${struct.course_singular.toLowerCase()} and ${struct.period_type} first.`);
      return;
    }
    const form = new FormData();
    form.append('file', file);
    try {
      const params = new URLSearchParams({
        course_id: cId,
        session_id: per.session_id,
        period_id: per.id,
      });
      const res = await apiRequest(`/institutions/${instId}/results/bulk-import?${params.toString()}`, { method: 'POST', body: form }, true);
      qc.invalidateQueries({ queryKey: ['results', instId] });
      notify(`Uploaded ${res.saved_count} draft scores (${res.error_count} row errors).`);
    } catch (err: any) {
      notify(err.message);
    }
  };

  const handleSubmitIdsToExamOfficer = async (ids: string[]) => {
    if (ids.length === 0) return;
    try {
      const res = await apiRequest(`/institutions/${instId}/results/submit`, {
        method: 'POST',
        body: JSON.stringify({ result_ids: ids }),
      });
      qc.invalidateQueries({ queryKey: ['results', instId] });
      notify(`Submitted ${res.submitted_count} score(s) to the Examination Officer for moderation.`);
    } catch (err: any) {
      notify(err.message);
    }
  };

  const activeRosterCourse = myCourses.find((c: any) => c.id === selectedRosterCourseId) || myCourses[0];
  const rosterStudents = myStudents.filter((s: any) => {
    if (!activeRosterCourse) return false;
    return !activeRosterCourse.department_id || s.department_id === activeRosterCourse.department_id;
  });

  return (
    <DashboardShell portalTitle={`${activeInst.name} • ${roleLabel}`} tabs={tabs} activeTab={activeTab} onTabChange={setActiveTab}>
      {/* Scoped Academic Access Banner */}
      <div className="mb-5 rounded-xl border border-royal-500/25 bg-royal-500/5 px-4 py-3 flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="text-xs font-extrabold uppercase tracking-wider text-royal-700 dark:text-royal-300">
            {roleLabel} Workspace — Scoped Strictly to Assigned {struct.course_plural}
          </p>
          <p className="text-xs text-slate-600 dark:text-slate-300 mt-0.5">
            Enter or upload CA & exam scores for your assigned {struct.course_plural.toLowerCase()}, then submit to the <b>Examination Officer</b>. Institutional settings, transcripts, staff, and billing are restricted to Registry/Admin.
          </p>
        </div>
        <span className="rounded-lg bg-royal-600/10 px-2.5 py-1 text-xs font-bold text-royal-700 dark:text-royal-300">
          {myCourses.length} Assigned {myCourses.length === 1 ? struct.course_singular : struct.course_plural}
        </span>
      </div>

      {feedback && (
        <div className="mb-5 rounded-lg border border-royal-500/30 bg-royal-500/10 px-4 py-3 text-sm font-medium text-royal-700 dark:text-royal-300">
          {feedback}
        </div>
      )}

      {returnedByEo.length > 0 && (
        <div className="mb-5 rounded-xl border border-rose-500/40 bg-rose-500/10 px-4 py-3 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2 text-xs font-semibold text-rose-700 dark:text-rose-300">
            <AlertCircle className="h-4 w-4 shrink-0" />
            <span>
              {returnedByEo.length} score entry(ies) were returned by the Examination Officer for revision. Review notes in Score Entry & Upload.
            </span>
          </div>
          {activeTab !== 'entry' && (
            <button type="button" onClick={() => setActiveTab('entry')} className="btn-secondary text-xs py-1 px-2.5">
              Revise Returned Scores →
            </button>
          )}
        </div>
      )}

      {activeTab === 'overview' && (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="card p-5">
              <p className="text-xs font-semibold uppercase text-slate-500">My Assigned {struct.course_plural}</p>
              <p className="mt-2 text-3xl font-extrabold text-slate-900 dark:text-white">{myCourses.length}</p>
            </div>
            <div className="card p-5">
              <p className="text-xs font-semibold uppercase text-slate-500">Unsubmitted Drafts</p>
              <p className="mt-2 text-3xl font-extrabold text-amber-600">{drafts.length}</p>
            </div>
            <div className="card p-5">
              <p className="text-xs font-semibold uppercase text-slate-500">With Exam Officer / Registry</p>
              <p className="mt-2 text-3xl font-extrabold text-royal-600 dark:text-royal-400">{inReviewEntries.length}</p>
            </div>
            <div className="card p-5">
              <p className="text-xs font-semibold uppercase text-slate-500">Published Results (My {struct.course_plural})</p>
              <p className="mt-2 text-3xl font-extrabold text-emerald-600">{publishedEntries.length}</p>
            </div>
          </div>

          <div className="card p-6 flex flex-wrap items-center justify-between gap-4">
            <div>
              <h2 className="text-base font-bold text-slate-900 dark:text-white">Quick Score Entry & Submission</h2>
              <p className="text-xs text-slate-500 mt-1">
                Record continuous assessment (CA) and examination marks, or upload your class spreadsheet for Examination Officer review.
              </p>
            </div>
            <button type="button" onClick={() => setActiveTab('entry')} className="btn-primary text-xs">
              <ClipboardEdit className="h-4 w-4" /> Enter / Submit Scores
            </button>
          </div>

          <div className="card p-6">
            <h2 className="text-base font-bold text-slate-900 dark:text-white mb-4">
              Grade Distribution Across My Assigned {struct.course_plural}
            </h2>
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={gradeChartData}>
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

      {activeTab === 'courses' && (
        <div className="space-y-6">
          {myCourses.length === 0 ? (
            <div className="card p-8 text-center text-sm text-slate-500">
              No {struct.course_plural.toLowerCase()} are currently assigned to your account. Ask your Institution Administrator to assign your {struct.course_plural.toLowerCase()}.
            </div>
          ) : (
            <>
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
                {myCourses.map((c: any) => {
                  const dept = departments.find((d: any) => d.id === c.department_id);
                  const courseResults = myResults.filter((r: any) => r.course_id === c.id);
                  const active = activeRosterCourse?.id === c.id;
                  return (
                    <button
                      key={c.id}
                      type="button"
                      onClick={() => setSelectedRosterCourseId(c.id)}
                      className={`card p-5 text-left transition ${
                        active ? 'border-royal-600 ring-1 ring-royal-600/30' : 'hover:border-royal-500/50'
                      }`}
                    >
                      <div className="flex items-center justify-between">
                        <span className="rounded-lg bg-royal-500/10 px-2.5 py-1 text-xs font-mono font-bold text-royal-700 dark:text-royal-300">
                          {c.code}
                        </span>
                        <span className="text-xs text-slate-500">
                          {struct.level_singular} {c.level}
                          {struct.use_credit_units ? ` • ${c.credit_units} Units` : ''}
                        </span>
                      </div>
                      <h3 className="mt-3 font-bold text-slate-900 dark:text-white">{c.title}</h3>
                      <p className="mt-1 text-xs text-slate-500">
                        {dept ? `${dept.name} (${dept.code})` : struct.subdivision_singular}
                      </p>
                      <p className="mt-4 pt-2 border-t border-slate-100 dark:border-slate-800 text-xs font-semibold text-emerald-600">
                        {courseResults.length} recorded score(s)
                      </p>
                    </button>
                  );
                })}
              </div>

              {activeRosterCourse && (
                <div className="card p-6 overflow-x-auto">
                  <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
                    <h3 className="font-bold text-slate-900 dark:text-white">
                      {activeRosterCourse.code} — {activeRosterCourse.title} Student Roster ({rosterStudents.length})
                    </h3>
                    <button
                      type="button"
                      onClick={() => {
                        setScoreForm((f) => ({ ...f, course_id: activeRosterCourse.id }));
                        setActiveTab('entry');
                      }}
                      className="btn-primary text-xs py-1.5 px-3"
                    >
                      Enter Scores for {activeRosterCourse.code} →
                    </button>
                  </div>
                  <table className="w-full text-left text-sm">
                    <thead className="text-xs uppercase text-slate-500 border-b border-slate-200 dark:border-slate-800">
                      <tr>
                        <th className="py-2">{struct.student_id_label}</th>
                        <th className="py-2">Student Name</th>
                        <th className="py-2">{struct.level_singular}</th>
                        <th className="py-2">Current {activeRosterCourse.code} Score</th>
                        <th className="py-2">Stage</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                      {rosterStudents.map((stu: any) => {
                        const existing = myResults.find(
                          (r: any) => r.student_id === stu.id && r.course_id === activeRosterCourse.id
                        );
                        return (
                          <tr key={stu.id}>
                            <td className="py-2 font-mono text-xs font-semibold">{stu.student_number}</td>
                            <td className="py-2 font-medium">{stu.full_name}</td>
                            <td className="py-2 text-xs">{stu.current_level}</td>
                            <td className="py-2 text-xs font-bold">
                              {existing ? `${existing.total_score} (${existing.grade})` : <span className="text-slate-400">Not entered</span>}
                            </td>
                            <td className="py-2">
                              {existing ? <StatusBadge status={existing.status} /> : <span className="text-xs text-slate-400">—</span>}
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              )}
            </>
          )}
        </div>
      )}

      {activeTab === 'entry' && (
        <div className="space-y-6">
          <div className="grid gap-6 lg:grid-cols-3">
            {/* Manual Score Entry */}
            <div className="card p-6 space-y-4 lg:col-span-2">
              <h2 className="font-bold text-slate-900 dark:text-white">
                Enter or Revise Draft Score (Assigned {struct.course_plural} Only)
              </h2>
              <form
                className="grid sm:grid-cols-2 gap-3"
                onSubmit={async (e) => {
                  e.preventDefault();
                  const selPeriod = allPeriods.find((p: any) => p.id === scoreForm.period_id);
                  try {
                    await apiRequest(`/institutions/${instId}/results`, {
                      method: 'POST',
                      body: JSON.stringify({
                        course_id: scoreForm.course_id,
                        student_id: scoreForm.student_id,
                        session_id: selPeriod?.session_id || sessions[0]?.id,
                        period_id: scoreForm.period_id,
                        ca_score: Number(scoreForm.ca_score),
                        exam_score: Number(scoreForm.exam_score),
                        teacher_comment: scoreForm.teacher_comment || undefined,
                      }),
                    });
                    qc.invalidateQueries({ queryKey: ['results', instId] });
                    notify('Draft score saved and auto-graded.');
                  } catch (err: any) {
                    notify(err.message);
                  }
                }}
              >
                <select
                  required
                  className="input text-xs"
                  value={scoreForm.course_id}
                  onChange={(e) => setScoreForm({ ...scoreForm, course_id: e.target.value, student_id: '' })}
                >
                  <option value="">Select Assigned {struct.course_singular}</option>
                  {myCourses.map((c: any) => (
                    <option key={c.id} value={c.id}>{c.code} — {c.title}</option>
                  ))}
                </select>

                <select
                  required
                  className="input text-xs"
                  value={scoreForm.period_id}
                  onChange={(e) => setScoreForm({ ...scoreForm, period_id: e.target.value })}
                >
                  <option value="">Select {struct.period_type === 'term' ? 'Term' : 'Semester'}</option>
                  {allPeriods.map((p: any) => (
                    <option key={p.id} value={p.id}>{p.label}</option>
                  ))}
                </select>

                <select
                  required
                  className="input text-xs sm:col-span-2"
                  value={scoreForm.student_id}
                  onChange={(e) => setScoreForm({ ...scoreForm, student_id: e.target.value })}
                >
                  <option value="">Select Student ({eligibleStudentsForSelectedCourse.length})</option>
                  {eligibleStudentsForSelectedCourse.map((s: any) => (
                    <option key={s.id} value={s.id}>
                      {s.student_number} — {s.full_name} ({struct.level_singular} {s.current_level})
                    </option>
                  ))}
                </select>

                <div>
                  <label className="block text-[11px] font-semibold uppercase text-slate-500 mb-1">CA Score</label>
                  <input required type="number" min="0" max="100" step="0.5" className="input text-xs" value={scoreForm.ca_score} onChange={(e) => setScoreForm({ ...scoreForm, ca_score: e.target.value })} />
                </div>
                <div>
                  <label className="block text-[11px] font-semibold uppercase text-slate-500 mb-1">Examination Score</label>
                  <input required type="number" min="0" max="100" step="0.5" className="input text-xs" value={scoreForm.exam_score} onChange={(e) => setScoreForm({ ...scoreForm, exam_score: e.target.value })} />
                </div>

                <input
                  className="input text-xs sm:col-span-2"
                  placeholder="Optional Lecturer / Teacher Remark"
                  value={scoreForm.teacher_comment}
                  onChange={(e) => setScoreForm({ ...scoreForm, teacher_comment: e.target.value })}
                />

                <button type="submit" className="btn-primary sm:col-span-2 text-xs">Save Draft Score</button>
              </form>
            </div>

            {/* Bulk Spreadsheet Upload */}
            <div className="card p-6 space-y-3">
              <div className="flex items-center justify-between">
                <h2 className="font-bold text-slate-900 dark:text-white flex items-center gap-2 text-sm">
                  <Upload className="h-4 w-4 text-royal-600" /> Bulk Score Sheet
                </h2>
                <button type="button" onClick={downloadScoreTemplate} className="btn-secondary text-xs py-1 px-2">
                  <Download className="h-3.5 w-3.5" /> CSV
                </button>
              </div>
              <p className="text-xs text-slate-500">
                Upload CSV or Excel (<code>student_number, ca_score, exam_score</code>) for one of your assigned {struct.course_plural.toLowerCase()}.
              </p>
              <select className="input text-xs" value={bulkCourseId} onChange={(e) => setBulkCourseId(e.target.value)}>
                <option value="">Select {struct.course_singular}</option>
                {myCourses.map((c: any) => (
                  <option key={c.id} value={c.id}>{c.code} — {c.title}</option>
                ))}
              </select>
              <select className="input text-xs" value={bulkPeriodId} onChange={(e) => setBulkPeriodId(e.target.value)}>
                <option value="">Select {struct.period_type === 'term' ? 'Term' : 'Semester'}</option>
                {allPeriods.map((p: any) => (
                  <option key={p.id} value={p.id}>{p.label}</option>
                ))}
              </select>
              <input type="file" accept=".csv,.xlsx" onChange={handleBulkScoreUpload} className="input text-xs" />
            </div>
          </div>

          {/* Draft & Returned Scores Ready to Submit to Exam Officer */}
          <div className="card p-6 space-y-4 overflow-x-auto">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h3 className="font-bold text-slate-900 dark:text-white">
                  Draft & Returned Scores Ready for Examination Officer ({editableEntries.length})
                </h3>
                <p className="text-xs text-slate-500">
                  Once submitted, scores move to the Examination Officer&apos;s moderation queue and are locked from direct editing unless returned.
                </p>
              </div>
              {editableEntries.length > 0 && (
                <button
                  type="button"
                  onClick={() => handleSubmitIdsToExamOfficer(editableEntries.map((r: any) => r.id))}
                  className="btn-primary text-xs"
                >
                  <Send className="h-3.5 w-3.5" /> Submit All {editableEntries.length} to Exam Officer
                </button>
              )}
            </div>

            {editableEntries.length === 0 ? (
              <p className="text-sm text-slate-500">No unsubmitted drafts or returned scores right now.</p>
            ) : (
              <table className="w-full text-left text-sm">
                <thead className="text-xs uppercase text-slate-500 border-b border-slate-200 dark:border-slate-800">
                  <tr>
                    <th className="py-2">Student</th>
                    <th className="py-2">{struct.course_singular}</th>
                    <th className="py-2">CA / Exam</th>
                    <th className="py-2">Total (Grade)</th>
                    <th className="py-2">Status / Exam Officer Note</th>
                    <th className="py-2 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                  {editableEntries.map((r: any) => (
                    <tr key={r.id}>
                      <td className="py-2.5 font-medium">{r.student_name} <span className="text-xs text-slate-400">({r.student_number})</span></td>
                      <td className="py-2.5 font-mono text-xs">{r.course_code}</td>
                      <td className="py-2.5">{r.ca_score} / {r.exam_score}</td>
                      <td className="py-2.5 font-bold">{r.total_score} ({r.grade})</td>
                      <td className="py-2.5">
                        <StatusBadge status={r.status} />
                        {r.rejection_reason && (
                          <p className="mt-1 text-xs text-rose-600 font-medium">Note: {r.rejection_reason}</p>
                        )}
                      </td>
                      <td className="py-2.5 text-right space-x-1.5">
                        <button
                          type="button"
                          onClick={() =>
                            setScoreForm({
                              course_id: r.course_id,
                              period_id: r.period_id,
                              student_id: r.student_id,
                              ca_score: String(r.ca_score),
                              exam_score: String(r.exam_score),
                              teacher_comment: r.teacher_comment || '',
                            })
                          }
                          className="btn-secondary text-xs py-1 px-2.5"
                        >
                          Edit
                        </button>
                        <button
                          type="button"
                          onClick={() => handleSubmitIdsToExamOfficer([r.id])}
                          className="btn-primary text-xs py-1 px-2.5"
                        >
                          Submit to Exam Officer
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        </div>
      )}

      {activeTab === 'submissions' && (
        <div className="space-y-6">
          {correctingResult && (
            <div className="card p-6 space-y-3 border-amber-500/40">
              <div className="flex items-center justify-between">
                <h3 className="font-bold text-slate-900 dark:text-white text-sm">
                  Request Formal Post-Publication Correction — {correctingResult.student_name} ({correctingResult.course_code})
                </h3>
                <button type="button" onClick={() => setCorrectingResult(null)} className="text-xs text-slate-500 hover:underline">
                  Cancel
                </button>
              </div>
              <p className="text-xs text-slate-500">
                Published results cannot be overwritten directly. Submitting this request creates an immutable audit record for Registrar / Institution Admin approval.
              </p>
              <form
                className="grid sm:grid-cols-4 gap-3"
                onSubmit={async (e) => {
                  e.preventDefault();
                  try {
                    await apiRequest(`/institutions/${instId}/results/${correctingResult.id}/corrections`, {
                      method: 'POST',
                      body: JSON.stringify({
                        proposed_ca_score: Number(corrForm.proposed_ca_score),
                        proposed_exam_score: Number(corrForm.proposed_exam_score),
                        justification: corrForm.justification,
                      }),
                    });
                    setCorrectingResult(null);
                    qc.invalidateQueries({ queryKey: ['lecturer-corrections', instId] });
                    notify('Formal result correction request submitted to Registrar / Admin.');
                  } catch (err: any) {
                    notify(err.message);
                  }
                }}
              >
                <input required type="number" step="0.5" placeholder="New CA" className="input text-xs" value={corrForm.proposed_ca_score} onChange={(e) => setCorrForm({ ...corrForm, proposed_ca_score: e.target.value })} />
                <input required type="number" step="0.5" placeholder="New Exam" className="input text-xs" value={corrForm.proposed_exam_score} onChange={(e) => setCorrForm({ ...corrForm, proposed_exam_score: e.target.value })} />
                <input required minLength={5} placeholder="Official justification (min 5 chars)" className="input text-xs sm:col-span-2" value={corrForm.justification} onChange={(e) => setCorrForm({ ...corrForm, justification: e.target.value })} />
                <button type="submit" className="btn-primary text-xs sm:col-span-4">Submit Formal Correction Request</button>
              </form>
            </div>
          )}

          <div className="card p-6 overflow-x-auto">
            <h2 className="font-bold text-slate-900 dark:text-white mb-4">
              Submitted & Published Results History ({inReviewEntries.length + publishedEntries.length})
            </h2>
            <table className="w-full text-left text-sm">
              <thead className="text-xs uppercase text-slate-500 border-b border-slate-200 dark:border-slate-800">
                <tr>
                  <th className="py-2">Student</th>
                  <th className="py-2">{struct.course_singular}</th>
                  <th className="py-2">CA / Exam</th>
                  <th className="py-2">Total (Grade)</th>
                  <th className="py-2">Approval Stage</th>
                  <th className="py-2 text-right">Post-Publish Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                {[...inReviewEntries, ...publishedEntries].map((r: any) => (
                  <tr key={r.id}>
                    <td className="py-2.5 font-medium">{r.student_name} <span className="text-xs text-slate-400">({r.student_number})</span></td>
                    <td className="py-2.5 font-mono text-xs">{r.course_code}</td>
                    <td className="py-2.5">{r.ca_score} / {r.exam_score}</td>
                    <td className="py-2.5 font-bold">{r.total_score} ({r.grade})</td>
                    <td className="py-2.5"><StatusBadge status={r.status} /></td>
                    <td className="py-2.5 text-right">
                      {r.status === 'published' ? (
                        <button
                          type="button"
                          onClick={() => {
                            setCorrectingResult(r);
                            setCorrForm({
                              proposed_ca_score: String(r.ca_score),
                              proposed_exam_score: String(r.exam_score),
                              justification: '',
                            });
                          }}
                          className="btn-secondary text-xs py-1 px-2.5"
                        >
                          Request Correction
                        </button>
                      ) : (
                        <span className="text-xs text-slate-400">In Moderation</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {myCorrections.length > 0 && (
            <div className="card p-6 space-y-3 overflow-x-auto">
              <h3 className="font-bold text-slate-900 dark:text-white text-sm">My Submitted Correction Requests</h3>
              <table className="w-full text-left text-xs">
                <thead className="uppercase text-slate-500 border-b border-slate-200 dark:border-slate-800">
                  <tr>
                    <th className="py-2">Student / {struct.course_singular}</th>
                    <th className="py-2">Previous → Proposed</th>
                    <th className="py-2">Justification</th>
                    <th className="py-2">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                  {myCorrections.map((c: any) => (
                    <tr key={c.id}>
                      <td className="py-2 font-medium">{c.student_name} • <span className="font-mono">{c.course_code}</span></td>
                      <td className="py-2">{c.previous?.total_score} → <b>{c.proposed?.total_score}</b></td>
                      <td className="py-2 text-slate-500">{c.justification}</td>
                      <td className="py-2"><StatusBadge status={c.status} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {activeTab === 'settings' && <AccountSecurityPanel institutionId={instId} />}
    </DashboardShell>
  );
}
