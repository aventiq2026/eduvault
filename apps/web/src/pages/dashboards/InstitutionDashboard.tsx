import React, { useEffect, useMemo, useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import {
  BarChart3,
  BookOpen,
  Check,
  CheckCircle,
  ClipboardList,
  CreditCard,
  Download,
  FileText,
  FolderTree,
  GraduationCap,
  KeyRound,
  Pencil,
  Settings,
  ShieldCheck,
  Sliders,
  Trash2,
  Upload,
  UserPlus,
  Users,
  X,
} from 'lucide-react';
import { Link, useNavigate } from 'react-router-dom';
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { AccountSecurityPanel } from '../../components/AccountSecurityPanel';
import { DashboardShell, NavTab } from '../../components/DashboardShell';
import { InstitutionRecordsExplorer } from '../../components/InstitutionRecordsExplorer';
import { StatusBadge } from '../../components/StatusBadge';
import { useAuth } from '../../context/AuthContext';
import { apiRequest, getAccessToken, openSignedCredentialPdf } from '../../lib/api';
import { formatHierarchyChain, getInstitutionStructure, StructureConfig } from '../../lib/institutionStructure';

export function InstitutionDashboard() {
  const { user } = useAuth();
  const navigate = useNavigate();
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

  const isInstAdmin = user?.role === 'institution_admin';
  const delegationPolicy = useMemo(() => {
    const isSecondary = activeInst?.category === 'Secondary School';
    return {
      course_allocation_roles:
        activeInst?.delegation_policy?.course_allocation_roles ||
        (isSecondary ? ['institution_admin', 'exam_officer', 'registrar'] : ['institution_admin', 'hod', 'exam_officer']),
      registrar_can_create_staff: activeInst?.delegation_policy?.registrar_can_create_staff ?? true,
      hod_can_create_lecturers: activeInst?.delegation_policy?.hod_can_create_lecturers ?? true,
      exam_officer_can_create_lecturers: activeInst?.delegation_policy?.exam_officer_can_create_lecturers ?? isSecondary,
      hod_can_review_results: activeInst?.delegation_policy?.hod_can_review_results ?? true,
    };
  }, [activeInst]);

  const canAllocateLecturers =
    !user?.role || user.role === 'super_admin' || delegationPolicy.course_allocation_roles.includes(user.role);

  const canManageStaff =
    isInstAdmin ||
    (user?.role === 'registrar' && delegationPolicy.registrar_can_create_staff) ||
    (user?.role === 'hod' && delegationPolicy.hod_can_create_lecturers) ||
    (user?.role === 'exam_officer' && delegationPolicy.exam_officer_can_create_lecturers);

  const creatableStaffRoles = useMemo(() => {
    if (isInstAdmin || user?.role === 'super_admin') {
      return [
        { value: 'lecturer', label: 'Lecturer / Teacher' },
        { value: 'hod', label: 'Head of Department (HOD)' },
        { value: 'exam_officer', label: 'Examination Officer / Deputy Principal' },
        { value: 'registrar', label: 'Registrar' },
        { value: 'institution_admin', label: 'Institution Admin' },
      ];
    }
    if (user?.role === 'registrar') {
      return [
        { value: 'hod', label: 'Head of Department (HOD)' },
        { value: 'exam_officer', label: 'Examination Officer' },
        { value: 'lecturer', label: 'Lecturer / Teacher' },
      ];
    }
    return [{ value: 'lecturer', label: 'Lecturer / Teacher' }];
  }, [isInstAdmin, user?.role]);

  const tabs: NavTab[] = useMemo(() => {
    const base: NavTab[] = [
      { id: 'overview', label: 'Overview', icon: BarChart3 },
      { id: 'records', label: 'Academic Records', icon: FolderTree },
      { id: 'academic', label: 'Academic Structure', icon: BookOpen },
      { id: 'students', label: 'Students & Import', icon: GraduationCap },
      { id: 'results', label: 'Results Workflow', icon: ClipboardList },
      { id: 'transcripts', label: 'Transcripts', icon: FileText },
      { id: 'verifications', label: 'Verifications', icon: ShieldCheck },
    ];
    if (canManageStaff) {
      base.push({ id: 'staff', label: 'Staff & Roles', icon: Users });
    }
    if (isInstAdmin) {
      base.push(
        { id: 'integrations', label: 'API & Exports', icon: KeyRound },
        { id: 'billing', label: 'Subscription & Billing', icon: CreditCard }
      );
    }
    base.push({ id: 'settings', label: 'Settings & Security', icon: Settings });
    return base;
  }, [isInstAdmin, canManageStaff]);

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
    enabled: Boolean(instId),
  });
  const { data: results = [] } = useQuery<any[]>({
    queryKey: ['results', instId],
    queryFn: () => apiRequest(`/institutions/${instId}/results`),
    enabled: Boolean(instId),
  });
  const { data: transcriptReqs = [] } = useQuery<any[]>({
    queryKey: ['inst-transcripts', instId],
    queryFn: () => apiRequest(`/transcripts/requests?institution_id=${instId}`),
    enabled: Boolean(instId),
  });
  const { data: verificationReqs = [] } = useQuery<any[]>({
    queryKey: ['inst-verifications', instId],
    queryFn: () => apiRequest(`/verifications/requests?institution_id=${instId}`),
    enabled: Boolean(instId),
  });
  const { data: staff = [] } = useQuery<any[]>({
    queryKey: ['staff', instId],
    queryFn: () => apiRequest(`/institutions/${instId}/staff`),
    enabled: Boolean(instId) && (activeTab === 'staff' || activeTab === 'academic'),
  });
  const { data: corrections = [] } = useQuery<any[]>({
    queryKey: ['result-corrections', instId],
    queryFn: () => apiRequest(`/institutions/${instId}/results/corrections`),
    enabled: Boolean(instId) && activeTab === 'results',
  });
  const { data: plans = [] } = useQuery<any[]>({
    queryKey: ['inst-plans', activeInst?.country, activeInst?.category],
    queryFn: () =>
      apiRequest(
        `/billing/plans?target_type=institution&country=${encodeURIComponent(activeInst?.country || '')}&institution_category=${encodeURIComponent(activeInst?.category || '')}`
      ),
    enabled: Boolean(activeInst) && activeTab === 'billing',
  });
  const { data: apiKeys = [] } = useQuery<any[]>({
    queryKey: ['inst-apikeys', instId],
    queryFn: () => apiRequest(`/integrations/api-keys?institution_id=${instId}`),
    enabled: Boolean(instId) && activeTab === 'integrations',
  });

  const [newKeyLabel, setNewKeyLabel] = useState('University SIS Sync');
  const [rawCreatedKey, setRawCreatedKey] = useState('');
  const [checkingOutPlan, setCheckingOutPlan] = useState<string | null>(null);

  // Structure customizer state
  const [showStructCustomizer, setShowStructCustomizer] = useState(false);
  const [structDraft, setStructDraft] = useState<StructureConfig>(struct);
  useEffect(() => {
    setStructDraft(struct);
  }, [struct]);

  // Academic Structure form states
  const [facForm, setFacForm] = useState({ name: '', code: '' });
  const [deptForm, setDeptForm] = useState({ faculty_id: '', name: '', code: '' });
  const [progForm, setProgForm] = useState({
    department_id: '',
    name: '',
    code: '',
    degree_type: 'B.Sc.',
    duration_years: '4',
    min_credits_graduation: '120',
  });
  const [courseForm, setCourseForm] = useState({
    department_id: '',
    programme_id: '',
    code: '',
    title: '',
    credit_units: '3',
    level: struct.level_options[0] || '100',
    lecturer_user_id: '',
  });
  const [sessName, setSessName] = useState('2026/2027');
  const [editingFac, setEditingFac] = useState<{ id: string; name: string; code: string } | null>(null);
  const [editingDept, setEditingDept] = useState<{ id: string; faculty_id: string; name: string; code: string } | null>(null);
  const [editingProg, setEditingProg] = useState<{
    id: string;
    department_id: string;
    name: string;
    code: string;
    degree_type: string;
    duration_years: string;
  } | null>(null);
  const [editingSess, setEditingSess] = useState<{ id: string; name: string } | null>(null);
  const [editingCourse, setEditingCourse] = useState<{
    id: string;
    department_id: string;
    code: string;
    title: string;
    credit_units: string;
    level: string;
  } | null>(null);

  // Student registration & filtering states
  const [stuForm, setStuForm] = useState({
    student_number: '',
    full_name: '',
    email: '',
    faculty_id: '',
    department_id: '',
    programme_id: '',
    current_level: struct.level_options[0] || '100',
    admission_year: '2026',
  });
  const [stuFilterFac, setStuFilterFac] = useState('');
  const [stuFilterDept, setStuFilterDept] = useState('');
  const [stuFilterLevel, setStuFilterLevel] = useState('');
  const [importPreview, setImportPreview] = useState<any | null>(null);
  const [showQuickProg, setShowQuickProg] = useState(false);
  const [quickProgForm, setQuickProgForm] = useState({ name: '', code: '' });
  const [showQuickLecturer, setShowQuickLecturer] = useState(false);
  const [quickLecturerForm, setQuickLecturerForm] = useState({ full_name: '', email: '' });

  // Results workflow cascading collection & filter states
  const [entryScope, setEntryScope] = useState({ faculty_id: '', department_id: '', level: '' });
  const [scoreForm, setScoreForm] = useState({
    student_id: '',
    course_id: '',
    session_id: '',
    period_id: '',
    ca_score: '25',
    exam_score: '60',
  });
  const [resFilterFac, setResFilterFac] = useState('');
  const [resFilterDept, setResFilterDept] = useState('');
  const [resFilterStatus, setResFilterStatus] = useState('');

  // Direct transcript issuance on Transcripts tab
  const [directTrDept, setDirectTrDept] = useState('');
  const [directTrStudent, setDirectTrStudent] = useState('');
  const [directTrType, setDirectTrType] = useState('official');
  const [directTrPurpose, setDirectTrPurpose] = useState('Official Institutional Transcript');

  const [staffForm, setStaffForm] = useState({ full_name: '', email: '', role: 'lecturer', department_id: '' });
  const [delegationDraft, setDelegationDraft] = useState(delegationPolicy);
  useEffect(() => {
    setDelegationDraft(delegationPolicy);
  }, [delegationPolicy]);

  const notify = (msg: string) => {
    setFeedback(msg);
    setTimeout(() => setFeedback(''), 5000);
  };

  const downloadReport = async (fmt: 'csv' | 'xlsx' | 'pdf') => {
    const res = await fetch(`/api/v1/reports/institution/${instId}/export?format=${fmt}`, {
      headers: { Authorization: `Bearer ${getAccessToken()}` },
    });
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${activeInst.slug}_report.${fmt}`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const downloadStudentTemplate = async () => {
    const res = await fetch(`/api/v1/institutions/${instId}/students/import/template`, {
      headers: { Authorization: `Bearer ${getAccessToken()}` },
    });
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'eduvault_students_template.csv';
    a.click();
    URL.revokeObjectURL(url);
  };

  if (!activeInst) {
    return (
      <DashboardShell portalTitle="Institution Portal" tabs={tabs} activeTab={activeTab} onTabChange={setActiveTab}>
        <div className="card p-10 text-center max-w-xl mx-auto">
          <h2 className="text-xl font-bold text-slate-900 dark:text-white">No Institution Registered Yet</h2>
          <p className="mt-2 text-sm text-slate-500">
            Complete institutional onboarding to configure your administrative structure, students, and signed transcripts.
          </p>
          <Link to="/institution-onboarding" className="btn-primary mt-6">
            Register Your Institution
          </Link>
        </div>
      </DashboardShell>
    );
  }

  const allPeriods = sessions.flatMap((s: any) =>
    (s.periods || []).map((p: any) => ({ ...p, session_id: s.id, label: `${s.name} — ${p.name}` }))
  );

  const handleBulkPreview = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const form = new FormData();
    form.append('file', file);
    try {
      const data = await apiRequest(`/institutions/${instId}/students/import/preview`, { method: 'POST', body: form }, true);
      setImportPreview(data);
    } catch (err: any) {
      notify(err.message);
    }
  };

  const commitImport = async () => {
    if (!importPreview?.valid_rows?.length) return;
    const res = await apiRequest(`/institutions/${instId}/students/import/commit`, {
      method: 'POST',
      body: JSON.stringify({ rows: importPreview.valid_rows, is_imported_historical: false }),
    });
    setImportPreview(null);
    qc.invalidateQueries({ queryKey: ['students', instId] });
    qc.invalidateQueries({ queryKey: ['inst-hierarchy', instId] });
    notify(`Imported ${res.imported_count} students into institutional structure.`);
  };

  const runResultAction = async (url: string, body?: any, msg?: string) => {
    try {
      await apiRequest(url, { method: 'POST', body: body ? JSON.stringify(body) : undefined });
      qc.invalidateQueries({ queryKey: ['results', instId] });
      qc.invalidateQueries({ queryKey: ['inst-hierarchy', instId] });
      qc.invalidateQueries({ queryKey: ['inst-analytics', instId] });
      if (msg) notify(msg);
    } catch (err: any) {
      notify(err.message);
    }
  };

  const openStudentInExplorer = (studentId: string) => {
    setFocusedStudentId(studentId);
    setActiveTab('records');
  };

  const filteredStudentsList = students.filter((s: any) => {
    if (stuFilterFac && s.faculty_id !== stuFilterFac) return false;
    if (stuFilterDept && s.department_id !== stuFilterDept) return false;
    if (stuFilterLevel && s.current_level !== stuFilterLevel) return false;
    return true;
  });

  const scopedEntryDepts = departments.filter(
    (d: any) => !entryScope.faculty_id || d.faculty_id === entryScope.faculty_id
  );
  const scopedEntryCourses = courses.filter((c: any) => {
    if (entryScope.department_id && c.department_id && c.department_id !== entryScope.department_id) return false;
    if (entryScope.faculty_id && !entryScope.department_id) {
      const deptIds = new Set(scopedEntryDepts.map((d: any) => d.id));
      if (c.department_id && !deptIds.has(c.department_id)) return false;
    }
    return true;
  });
  const scopedEntryStudents = students.filter((s: any) => {
    if (entryScope.faculty_id && s.faculty_id !== entryScope.faculty_id) return false;
    if (entryScope.department_id && s.department_id !== entryScope.department_id) return false;
    if (entryScope.level && s.current_level !== entryScope.level) return false;
    return true;
  });

  const filteredPipelineResults = results.filter((r: any) => {
    if (resFilterFac && r.faculty_id !== resFilterFac) return false;
    if (resFilterDept && r.department_id !== resFilterDept) return false;
    if (resFilterStatus && r.status !== resFilterStatus) return false;
    return true;
  });

  return (
    <DashboardShell
      portalTitle={activeInst.name}
      tabs={tabs}
      activeTab={activeTab}
      onTabChange={(tab) => {
        if (tab !== 'records') setFocusedStudentId(null);
        setActiveTab(tab);
      }}
    >
      <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
            {activeInst.category} • {activeInst.city}, {activeInst.country}
          </p>
          <p className="text-[11px] text-slate-400 mt-0.5">
            Administrative Structure: {formatHierarchyChain(struct).join(' → ')}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <span className="text-xs text-slate-500">Accreditation Status:</span>
          <StatusBadge status={activeInst.status} />
        </div>
      </div>

      {feedback && (
        <div className="mb-5 rounded-lg border border-royal-500/30 bg-royal-500/10 px-4 py-3 text-sm font-medium text-royal-700 dark:text-royal-300">
          {feedback}
        </div>
      )}

      {activeTab === 'overview' && (
        <div className="space-y-6">
          {(departments.length === 0 || courses.length === 0 || sessions.length === 0 || students.length === 0) && (
            <div className="card p-5 border-royal-500/30 bg-royal-500/5 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h2 className="text-sm font-bold text-slate-900 dark:text-white">
                    Quick Setup Guide — Get {activeInst.name} Running in 4 Steps
                  </h2>
                  <p className="text-xs text-slate-500">
                    Complete these steps in order. You can also add {struct.programme_plural.toLowerCase()} and lecturers inline as you go.
                  </p>
                </div>
              </div>
              <div className="grid gap-2 sm:grid-cols-4 text-xs">
                {[
                  {
                    step: '1. Structure',
                    done: departments.length > 0 && (!struct.use_programmes || programmes.length > 0),
                    detail: `${faculties.length} ${struct.division_plural}, ${departments.length} ${struct.subdivision_plural}`,
                    tab: 'academic',
                  },
                  {
                    step: '2. Sessions & Courses',
                    done: sessions.length > 0 && courses.length > 0,
                    detail: `${sessions.length} Sessions, ${courses.length} ${struct.course_plural}`,
                    tab: 'academic',
                  },
                  {
                    step: '3. Students',
                    done: students.length > 0,
                    detail: `${students.length} Enrolled`,
                    tab: 'students',
                  },
                  {
                    step: '4. Results',
                    done: results.length > 0,
                    detail: `${results.length} Recorded`,
                    tab: 'results',
                  },
                ].map((item) => (
                  <button
                    key={item.step}
                    type="button"
                    onClick={() => setActiveTab(item.tab)}
                    className={`p-3 rounded-lg border text-left transition ${
                      item.done
                        ? 'border-emerald-500/30 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300'
                        : 'border-slate-200 dark:border-slate-700 bg-white/60 dark:bg-slate-900/50 hover:border-royal-500/50'
                    }`}
                  >
                    <div className="flex items-center justify-between font-bold">
                      <span>{item.step}</span>
                      {item.done && <CheckCircle className="h-3.5 w-3.5 text-emerald-500" />}
                    </div>
                    <p className="text-[11px] opacity-80 mt-0.5">{item.detail}</p>
                  </button>
                ))}
              </div>
            </div>
          )}

          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {[
              { label: 'Enrolled Students', val: analytics?.total_students ?? 0 },
              { label: 'Published Results', val: analytics?.published_results ?? 0 },
              { label: 'Transcripts Issued', val: analytics?.transcripts_issued ?? 0 },
              { label: 'Pending Transcript Reqs', val: analytics?.pending_transcript_requests ?? 0 },
            ].map((k) => (
              <div key={k.label} className="card p-5">
                <p className="text-xs font-semibold uppercase text-slate-500">{k.label}</p>
                <p className="mt-2 text-3xl font-extrabold text-slate-900 dark:text-white">{k.val}</p>
              </div>
            ))}
          </div>

          {/* Quick Hierarchy Summary Card */}
          <div className="card p-6 flex flex-wrap items-center justify-between gap-4 border-royal-500/25">
            <div>
              <h2 className="text-base font-bold text-slate-900 dark:text-white">
                Explore Student Records by {activeInst.category} Hierarchy
              </h2>
              <p className="text-xs text-slate-500 mt-1">
                Drill down across {faculties.length} {struct.division_plural.toLowerCase()}, {departments.length}{' '}
                {struct.subdivision_plural.toLowerCase()}
                {struct.use_programmes ? `, and ${programmes.length} ${struct.programme_plural.toLowerCase()}` : ''} to inspect student GPAs and issue signed transcripts.
              </p>
            </div>
            <button type="button" onClick={() => setActiveTab('records')} className="btn-primary text-xs">
              <FolderTree className="h-4 w-4" /> Open Academic Records Explorer
            </button>
          </div>

          <div className="card p-6">
            <h2 className="text-base font-bold text-slate-900 dark:text-white mb-4">Published Grade Distribution</h2>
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

      {activeTab === 'academic' && (
        <div className="space-y-6">
          {/* Administrative Structure Blueprint & Customizer */}
          <div className="card p-6 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="font-bold text-slate-900 dark:text-white">
                  Administrative Record Structure ({activeInst.category})
                </h2>
                <p className="text-xs text-slate-500 mt-0.5">
                  Active Flow: <b>{formatHierarchyChain(struct).join(' → ')}</b>
                </p>
              </div>
              {user?.role === 'institution_admin' && (
                <button
                  type="button"
                  onClick={() => setShowStructCustomizer((v) => !v)}
                  className="btn-secondary text-xs"
                >
                  <Sliders className="h-3.5 w-3.5" />
                  {showStructCustomizer ? 'Close Structure Settings' : 'Customize Terminology & Tiers'}
                </button>
              )}
            </div>

            {showStructCustomizer && (
              <form
                className="pt-4 border-t border-slate-200 dark:border-slate-800 space-y-4"
                onSubmit={async (e) => {
                  e.preventDefault();
                  await apiRequest(`/institutions/${instId}`, {
                    method: 'PATCH',
                    body: JSON.stringify({ settings_json: { structure_config: structDraft } }),
                  });
                  qc.invalidateQueries({ queryKey: ['my-institutions'] });
                  qc.invalidateQueries({ queryKey: ['inst-hierarchy', instId] });
                  setShowStructCustomizer(false);
                  notify('Institutional administrative structure updated.');
                }}
              >
                <div className="grid sm:grid-cols-3 gap-3 text-xs">
                  <div>
                    <label className="block font-semibold text-slate-500 mb-1">Top Division Label (Singular / Plural)</label>
                    <div className="flex gap-2">
                      <input className="input text-xs" value={structDraft.division_singular} onChange={(e) => setStructDraft({ ...structDraft, division_singular: e.target.value })} />
                      <input className="input text-xs" value={structDraft.division_plural} onChange={(e) => setStructDraft({ ...structDraft, division_plural: e.target.value })} />
                    </div>
                  </div>
                  <div>
                    <label className="block font-semibold text-slate-500 mb-1">Sub-Division Label (Singular / Plural)</label>
                    <div className="flex gap-2">
                      <input className="input text-xs" value={structDraft.subdivision_singular} onChange={(e) => setStructDraft({ ...structDraft, subdivision_singular: e.target.value })} />
                      <input className="input text-xs" value={structDraft.subdivision_plural} onChange={(e) => setStructDraft({ ...structDraft, subdivision_plural: e.target.value })} />
                    </div>
                  </div>
                  <div>
                    <label className="block font-semibold text-slate-500 mb-1">Academic Track Label (Singular / Plural)</label>
                    <div className="flex gap-2">
                      <input className="input text-xs" value={structDraft.programme_singular} onChange={(e) => setStructDraft({ ...structDraft, programme_singular: e.target.value })} />
                      <input className="input text-xs" value={structDraft.programme_plural} onChange={(e) => setStructDraft({ ...structDraft, programme_plural: e.target.value })} />
                    </div>
                  </div>
                  <div>
                    <label className="block font-semibold text-slate-500 mb-1">Cohort / Level Label (Singular / Plural)</label>
                    <div className="flex gap-2">
                      <input className="input text-xs" value={structDraft.level_singular} onChange={(e) => setStructDraft({ ...structDraft, level_singular: e.target.value })} />
                      <input className="input text-xs" value={structDraft.level_plural} onChange={(e) => setStructDraft({ ...structDraft, level_plural: e.target.value })} />
                    </div>
                  </div>
                  <div>
                    <label className="block font-semibold text-slate-500 mb-1">Offering Label (Course / Subject / Module)</label>
                    <div className="flex gap-2">
                      <input className="input text-xs" value={structDraft.course_singular} onChange={(e) => setStructDraft({ ...structDraft, course_singular: e.target.value })} />
                      <input className="input text-xs" value={structDraft.course_plural} onChange={(e) => setStructDraft({ ...structDraft, course_plural: e.target.value })} />
                    </div>
                  </div>
                  <div>
                    <label className="block font-semibold text-slate-500 mb-1">Academic Calendar Mode</label>
                    <select
                      className="input text-xs"
                      value={structDraft.period_type}
                      onChange={(e) =>
                        setStructDraft({
                          ...structDraft,
                          period_type: e.target.value,
                          default_periods:
                            e.target.value === 'term'
                              ? ['First Term', 'Second Term', 'Third Term']
                              : ['First Semester', 'Second Semester'],
                        })
                      }
                    >
                      <option value="semester">Semesters (1st & 2nd Semester)</option>
                      <option value="term">Terms (1st, 2nd & 3rd Term)</option>
                    </select>
                  </div>
                </div>

                <div className="flex flex-wrap gap-5 text-xs pt-1">
                  <label className="inline-flex items-center gap-2 font-medium">
                    <input type="checkbox" checked={structDraft.use_faculties} onChange={(e) => setStructDraft({ ...structDraft, use_faculties: e.target.checked })} />
                    Enable {structDraft.division_plural} Tier
                  </label>
                  <label className="inline-flex items-center gap-2 font-medium">
                    <input type="checkbox" checked={structDraft.use_programmes} onChange={(e) => setStructDraft({ ...structDraft, use_programmes: e.target.checked })} />
                    Enable {structDraft.programme_plural} Tier
                  </label>
                  <label className="inline-flex items-center gap-2 font-medium">
                    <input type="checkbox" checked={structDraft.use_credit_units} onChange={(e) => setStructDraft({ ...structDraft, use_credit_units: e.target.checked })} />
                    Use Credit Units & Weighted GPA
                  </label>
                  <label className="inline-flex items-center gap-2 font-medium">
                    <input type="checkbox" checked={structDraft.use_class_positions} onChange={(e) => setStructDraft({ ...structDraft, use_class_positions: e.target.checked })} />
                    Show Ranked Class Positions by Default
                  </label>
                </div>

                <button type="submit" className="btn-primary text-xs">Save Administrative Structure</button>
              </form>
            )}
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            {/* 1. Top-Level Divisions (Faculties / Schools / Sections) */}
            {struct.use_faculties && (
              <div className="card p-6 space-y-4">
                <h2 className="font-bold text-slate-900 dark:text-white">
                  1. {struct.division_plural} ({faculties.length})
                </h2>
                <form
                  className="flex gap-2"
                  onSubmit={async (e) => {
                    e.preventDefault();
                    await apiRequest(`/institutions/${instId}/academic/faculties`, { method: 'POST', body: JSON.stringify(facForm) });
                    setFacForm({ name: '', code: '' });
                    qc.invalidateQueries({ queryKey: ['faculties', instId] });
                    qc.invalidateQueries({ queryKey: ['inst-hierarchy', instId] });
                    notify(`${struct.division_singular} created.`);
                  }}
                >
                  <input required placeholder={`${struct.division_singular} Name`} className="input" value={facForm.name} onChange={(e) => setFacForm({ ...facForm, name: e.target.value })} />
                  <input required placeholder="Code" className="input w-24 uppercase" value={facForm.code} onChange={(e) => setFacForm({ ...facForm, code: e.target.value })} />
                  <button className="btn-primary shrink-0">Add</button>
                </form>
                <ul className="divide-y divide-slate-200 dark:divide-slate-800 text-sm max-h-56 overflow-y-auto">
                  {faculties.map((f: any) => (
                    <li key={f.id} className="py-2 flex justify-between items-center gap-2">
                      {editingFac && editingFac.id === f.id ? (
                        <div className="flex flex-1 items-center gap-2">
                          <input
                            className="input py-1 text-xs"
                            value={editingFac.name}
                            onChange={(e) => setEditingFac((prev) => (prev ? { ...prev, name: e.target.value } : null))}
                          />
                          <input
                            className="input py-1 text-xs w-20 uppercase"
                            value={editingFac.code}
                            onChange={(e) => setEditingFac((prev) => (prev ? { ...prev, code: e.target.value } : null))}
                          />
                          <button
                            type="button"
                            title="Save"
                            className="p-1.5 text-emerald-600 hover:bg-emerald-500/10 rounded"
                            onClick={async () => {
                              if (!editingFac) return;
                              await apiRequest(`/institutions/${instId}/academic/faculties/${f.id}`, {
                                method: 'PATCH',
                                body: JSON.stringify({ name: editingFac.name, code: editingFac.code }),
                              });
                              setEditingFac(null);
                              qc.invalidateQueries({ queryKey: ['faculties', instId] });
                              qc.invalidateQueries({ queryKey: ['inst-hierarchy', instId] });
                              notify(`${struct.division_singular} updated.`);
                            }}
                          >
                            <Check className="h-4 w-4" />
                          </button>
                          <button
                            type="button"
                            title="Cancel"
                            className="p-1.5 text-slate-400 hover:text-slate-600 rounded"
                            onClick={() => setEditingFac(null)}
                          >
                            <X className="h-4 w-4" />
                          </button>
                        </div>
                      ) : (
                        <>
                          <span className="font-medium truncate">{f.name}</span>
                          <div className="flex items-center gap-2 shrink-0">
                            <span className="font-mono text-xs text-slate-500">{f.code}</span>
                            <button
                              type="button"
                              title={`Edit ${struct.division_singular}`}
                              className="p-1 text-slate-400 hover:text-royal-600 rounded"
                              onClick={() => setEditingFac({ id: f.id, name: f.name, code: f.code })}
                            >
                              <Pencil className="h-3.5 w-3.5" />
                            </button>
                            <button
                              type="button"
                              title={`Delete ${struct.division_singular}`}
                              className="p-1 text-slate-400 hover:text-rose-600 rounded"
                              onClick={async () => {
                                if (!confirm(`Delete ${f.name} (${f.code})?`)) return;
                                try {
                                  await apiRequest(`/institutions/${instId}/academic/faculties/${f.id}`, { method: 'DELETE' });
                                  qc.invalidateQueries({ queryKey: ['faculties', instId] });
                                  qc.invalidateQueries({ queryKey: ['inst-hierarchy', instId] });
                                  notify(`${struct.division_singular} deleted.`);
                                } catch (err: any) {
                                  notify(err.message);
                                }
                              }}
                            >
                              <Trash2 className="h-3.5 w-3.5" />
                            </button>
                          </div>
                        </>
                      )}
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {/* 2. Sub-Divisions (Departments / Streams) */}
            {struct.use_departments && (
              <div className="card p-6 space-y-4">
                <h2 className="font-bold text-slate-900 dark:text-white">
                  {struct.use_faculties ? '2.' : '1.'} {struct.subdivision_plural} ({departments.length})
                </h2>
                <form
                  className="grid sm:grid-cols-4 gap-2"
                  onSubmit={async (e) => {
                    e.preventDefault();
                    await apiRequest(`/institutions/${instId}/academic/departments`, {
                      method: 'POST',
                      body: JSON.stringify({
                        faculty_id: deptForm.faculty_id || undefined,
                        name: deptForm.name,
                        code: deptForm.code,
                      }),
                    });
                    setDeptForm({ ...deptForm, name: '', code: '' });
                    qc.invalidateQueries({ queryKey: ['departments', instId] });
                    qc.invalidateQueries({ queryKey: ['inst-hierarchy', instId] });
                    notify(`${struct.subdivision_singular} created.`);
                  }}
                >
                  {struct.use_faculties && (
                    <select
                      required={faculties.length > 0}
                      className="input text-xs sm:col-span-4"
                      value={deptForm.faculty_id}
                      onChange={(e) => setDeptForm({ ...deptForm, faculty_id: e.target.value })}
                    >
                      <option value="">Select Parent {struct.division_singular}</option>
                      {faculties.map((f: any) => (
                        <option key={f.id} value={f.id}>{f.name} ({f.code})</option>
                      ))}
                    </select>
                  )}
                  <input required placeholder={`${struct.subdivision_singular} Name`} className="input sm:col-span-2" value={deptForm.name} onChange={(e) => setDeptForm({ ...deptForm, name: e.target.value })} />
                  <input required placeholder="Code" className="input uppercase" value={deptForm.code} onChange={(e) => setDeptForm({ ...deptForm, code: e.target.value })} />
                  <button className="btn-primary">Add</button>
                </form>
                <ul className="divide-y divide-slate-200 dark:divide-slate-800 text-sm max-h-56 overflow-y-auto">
                  {departments.map((d: any) => {
                    const parentFac = faculties.find((f: any) => f.id === d.faculty_id);
                    return (
                      <li key={d.id} className="py-2 flex justify-between items-center gap-2">
                        {editingDept && editingDept.id === d.id ? (
                          <div className="flex flex-1 flex-wrap items-center gap-1.5">
                            {struct.use_faculties && (
                              <select
                                className="input py-1 text-xs w-32"
                                value={editingDept.faculty_id}
                                onChange={(e) => setEditingDept((prev) => (prev ? { ...prev, faculty_id: e.target.value } : null))}
                              >
                                <option value="">No Parent</option>
                                {faculties.map((f: any) => (
                                  <option key={f.id} value={f.id}>{f.code}</option>
                                ))}
                              </select>
                            )}
                            <input
                              className="input py-1 text-xs flex-1 min-w-[120px]"
                              value={editingDept.name}
                              onChange={(e) => setEditingDept((prev) => (prev ? { ...prev, name: e.target.value } : null))}
                            />
                            <input
                              className="input py-1 text-xs w-20 uppercase"
                              value={editingDept.code}
                              onChange={(e) => setEditingDept((prev) => (prev ? { ...prev, code: e.target.value } : null))}
                            />
                            <button
                              type="button"
                              title="Save"
                              className="p-1.5 text-emerald-600 hover:bg-emerald-500/10 rounded"
                              onClick={async () => {
                                if (!editingDept) return;
                                await apiRequest(`/institutions/${instId}/academic/departments/${d.id}`, {
                                  method: 'PATCH',
                                  body: JSON.stringify({
                                    faculty_id: editingDept.faculty_id || undefined,
                                    name: editingDept.name,
                                    code: editingDept.code,
                                  }),
                                });
                                setEditingDept(null);
                                qc.invalidateQueries({ queryKey: ['departments', instId] });
                                qc.invalidateQueries({ queryKey: ['inst-hierarchy', instId] });
                                notify(`${struct.subdivision_singular} updated.`);
                              }}
                            >
                              <Check className="h-4 w-4" />
                            </button>
                            <button
                              type="button"
                              title="Cancel"
                              className="p-1.5 text-slate-400 hover:text-slate-600 rounded"
                              onClick={() => setEditingDept(null)}
                            >
                              <X className="h-4 w-4" />
                            </button>
                          </div>
                        ) : (
                          <>
                            <div className="truncate">
                              <span className="font-medium">{d.name}</span>
                              {parentFac && (
                                <span className="ml-2 text-xs text-slate-400">({parentFac.code})</span>
                              )}
                            </div>
                            <div className="flex items-center gap-2 shrink-0">
                              <span className="font-mono text-xs text-slate-500">{d.code}</span>
                              <button
                                type="button"
                                title={`Edit ${struct.subdivision_singular}`}
                                className="p-1 text-slate-400 hover:text-royal-600 rounded"
                                onClick={() => setEditingDept({ id: d.id, faculty_id: d.faculty_id || '', name: d.name, code: d.code })}
                              >
                                <Pencil className="h-3.5 w-3.5" />
                              </button>
                              <button
                                type="button"
                                title={`Delete ${struct.subdivision_singular}`}
                                className="p-1 text-slate-400 hover:text-rose-600 rounded"
                                onClick={async () => {
                                  if (!confirm(`Delete ${d.name} (${d.code})?`)) return;
                                  try {
                                    await apiRequest(`/institutions/${instId}/academic/departments/${d.id}`, { method: 'DELETE' });
                                    qc.invalidateQueries({ queryKey: ['departments', instId] });
                                    qc.invalidateQueries({ queryKey: ['inst-hierarchy', instId] });
                                    notify(`${struct.subdivision_singular} deleted.`);
                                  } catch (err: any) {
                                    notify(err.message);
                                  }
                                }}
                              >
                                <Trash2 className="h-3.5 w-3.5" />
                              </button>
                            </div>
                          </>
                        )}
                      </li>
                    );
                  })}
                </ul>
              </div>
            )}

            {/* 3. Academic Tracks / Programmes */}
            {struct.use_programmes && (
              <div className="card p-6 space-y-4">
                <h2 className="font-bold text-slate-900 dark:text-white">
                  {struct.use_faculties ? '3.' : '2.'} {struct.programme_plural} ({programmes.length})
                </h2>
                <form
                  className="grid sm:grid-cols-3 gap-2"
                  onSubmit={async (e) => {
                    e.preventDefault();
                    await apiRequest(`/institutions/${instId}/academic/programmes`, {
                      method: 'POST',
                      body: JSON.stringify({
                        department_id: progForm.department_id || undefined,
                        name: progForm.name,
                        code: progForm.code,
                        degree_type: progForm.degree_type,
                        duration_years: Number(progForm.duration_years),
                        min_credits_graduation: Number(progForm.min_credits_graduation),
                      }),
                    });
                    setProgForm({ ...progForm, name: '', code: '' });
                    qc.invalidateQueries({ queryKey: ['programmes', instId] });
                    qc.invalidateQueries({ queryKey: ['inst-hierarchy', instId] });
                    notify(`${struct.programme_singular} created.`);
                  }}
                >
                  <select
                    required={departments.length > 0}
                    className="input text-xs sm:col-span-3"
                    value={progForm.department_id}
                    onChange={(e) => setProgForm({ ...progForm, department_id: e.target.value })}
                  >
                    <option value="">Select Parent {struct.subdivision_singular}</option>
                    {departments.map((d: any) => (
                      <option key={d.id} value={d.id}>{d.name} ({d.code})</option>
                    ))}
                  </select>
                  <input required placeholder={`${struct.programme_singular} Name`} className="input sm:col-span-2" value={progForm.name} onChange={(e) => setProgForm({ ...progForm, name: e.target.value })} />
                  <input required placeholder="Code (BSCS)" className="input uppercase" value={progForm.code} onChange={(e) => setProgForm({ ...progForm, code: e.target.value })} />
                  <input placeholder="Award (B.Sc., ND, Cert)" className="input text-xs" value={progForm.degree_type} onChange={(e) => setProgForm({ ...progForm, degree_type: e.target.value })} />
                  <input type="number" min="1" max="10" placeholder="Years" className="input text-xs" value={progForm.duration_years} onChange={(e) => setProgForm({ ...progForm, duration_years: e.target.value })} />
                  <button className="btn-primary text-xs">Add {struct.programme_singular}</button>
                </form>
                <ul className="divide-y divide-slate-200 dark:divide-slate-800 text-sm max-h-48 overflow-y-auto">
                  {programmes.map((p: any) => {
                    const parentDept = departments.find((d: any) => d.id === p.department_id);
                    return (
                      <li key={p.id} className="py-2 flex justify-between items-center gap-2">
                        {editingProg && editingProg.id === p.id ? (
                          <div className="flex flex-1 flex-wrap items-center gap-1.5">
                            <select
                              className="input py-1 text-xs w-32"
                              value={editingProg.department_id}
                              onChange={(e) => setEditingProg((prev) => (prev ? { ...prev, department_id: e.target.value } : null))}
                            >
                              <option value="">No Dept</option>
                              {departments.map((d: any) => (
                                <option key={d.id} value={d.id}>{d.code}</option>
                              ))}
                            </select>
                            <input
                              className="input py-1 text-xs flex-1 min-w-[120px]"
                              value={editingProg.name}
                              onChange={(e) => setEditingProg((prev) => (prev ? { ...prev, name: e.target.value } : null))}
                            />
                            <input
                              className="input py-1 text-xs w-20 uppercase"
                              value={editingProg.code}
                              onChange={(e) => setEditingProg((prev) => (prev ? { ...prev, code: e.target.value } : null))}
                            />
                            <input
                              className="input py-1 text-xs w-16"
                              value={editingProg.degree_type}
                              onChange={(e) => setEditingProg((prev) => (prev ? { ...prev, degree_type: e.target.value } : null))}
                            />
                            <input
                              type="number"
                              min="1"
                              max="10"
                              className="input py-1 text-xs w-14"
                              value={editingProg.duration_years}
                              onChange={(e) => setEditingProg((prev) => (prev ? { ...prev, duration_years: e.target.value } : null))}
                            />
                            <button
                              type="button"
                              title="Save"
                              className="p-1.5 text-emerald-600 hover:bg-emerald-500/10 rounded"
                              onClick={async () => {
                                if (!editingProg) return;
                                await apiRequest(`/institutions/${instId}/academic/programmes/${p.id}`, {
                                  method: 'PATCH',
                                  body: JSON.stringify({
                                    department_id: editingProg.department_id || undefined,
                                    name: editingProg.name,
                                    code: editingProg.code,
                                    degree_type: editingProg.degree_type,
                                    duration_years: Number(editingProg.duration_years),
                                  }),
                                });
                                setEditingProg(null);
                                qc.invalidateQueries({ queryKey: ['programmes', instId] });
                                qc.invalidateQueries({ queryKey: ['inst-hierarchy', instId] });
                                notify(`${struct.programme_singular} updated.`);
                              }}
                            >
                              <Check className="h-4 w-4" />
                            </button>
                            <button
                              type="button"
                              title="Cancel"
                              className="p-1.5 text-slate-400 hover:text-slate-600 rounded"
                              onClick={() => setEditingProg(null)}
                            >
                              <X className="h-4 w-4" />
                            </button>
                          </div>
                        ) : (
                          <>
                            <div className="truncate">
                              <span className="font-medium">{p.name}</span>
                              {parentDept && <span className="ml-2 text-xs text-slate-400">({parentDept.code})</span>}
                            </div>
                            <div className="flex items-center gap-2 shrink-0">
                              <span className="font-mono text-xs text-slate-500">{p.code}</span>
                              <button
                                type="button"
                                title={`Edit ${struct.programme_singular}`}
                                className="p-1 text-slate-400 hover:text-royal-600 rounded"
                                onClick={() =>
                                  setEditingProg({
                                    id: p.id,
                                    department_id: p.department_id || '',
                                    name: p.name,
                                    code: p.code,
                                    degree_type: p.degree_type || 'B.Sc.',
                                    duration_years: String(p.duration_years || 4),
                                  })
                                }
                              >
                                <Pencil className="h-3.5 w-3.5" />
                              </button>
                              <button
                                type="button"
                                title={`Delete ${struct.programme_singular}`}
                                className="p-1 text-slate-400 hover:text-rose-600 rounded"
                                onClick={async () => {
                                  if (!confirm(`Delete ${p.name} (${p.code})?`)) return;
                                  try {
                                    await apiRequest(`/institutions/${instId}/academic/programmes/${p.id}`, { method: 'DELETE' });
                                    qc.invalidateQueries({ queryKey: ['programmes', instId] });
                                    qc.invalidateQueries({ queryKey: ['inst-hierarchy', instId] });
                                    notify(`${struct.programme_singular} deleted.`);
                                  } catch (err: any) {
                                    notify(err.message);
                                  }
                                }}
                              >
                                <Trash2 className="h-3.5 w-3.5" />
                              </button>
                            </div>
                          </>
                        )}
                      </li>
                    );
                  })}
                </ul>
              </div>
            )}

            {/* 4. Academic Sessions & Semesters / Terms */}
            <div className="card p-6 space-y-4">
              <h2 className="font-bold text-slate-900 dark:text-white">
                Academic Sessions & {struct.period_type === 'term' ? 'Terms' : 'Semesters'} ({sessions.length})
              </h2>
              <form
                className="flex gap-2"
                onSubmit={async (e) => {
                  e.preventDefault();
                  await apiRequest(`/institutions/${instId}/academic/sessions`, {
                    method: 'POST',
                    body: JSON.stringify({ name: sessName, is_current: true }),
                  });
                  qc.invalidateQueries({ queryKey: ['sessions', instId] });
                  notify(`Academic session created with default ${struct.period_type}s.`);
                }}
              >
                <input required className="input" value={sessName} onChange={(e) => setSessName(e.target.value)} placeholder="2026/2027" />
                <button className="btn-primary shrink-0">Create Session</button>
              </form>
              <ul className="divide-y divide-slate-200 dark:divide-slate-800 text-sm">
                {sessions.map((s: any) => (
                  <li key={s.id} className="py-2 flex justify-between items-center gap-2">
                    {editingSess && editingSess.id === s.id ? (
                      <div className="flex flex-1 items-center gap-2">
                        <input
                          className="input py-1 text-xs"
                          value={editingSess.name}
                          onChange={(e) => setEditingSess((prev) => (prev ? { ...prev, name: e.target.value } : null))}
                        />
                        <button
                          type="button"
                          title="Save"
                          className="p-1.5 text-emerald-600 hover:bg-emerald-500/10 rounded"
                          onClick={async () => {
                            if (!editingSess) return;
                            await apiRequest(`/institutions/${instId}/academic/sessions/${s.id}`, {
                              method: 'PATCH',
                              body: JSON.stringify({ name: editingSess.name }),
                            });
                            setEditingSess(null);
                            qc.invalidateQueries({ queryKey: ['sessions', instId] });
                            notify('Academic session updated.');
                          }}
                        >
                          <Check className="h-4 w-4" />
                        </button>
                        <button
                          type="button"
                          title="Cancel"
                          className="p-1.5 text-slate-400 hover:text-slate-600 rounded"
                          onClick={() => setEditingSess(null)}
                        >
                          <X className="h-4 w-4" />
                        </button>
                      </div>
                    ) : (
                      <>
                        <div className="truncate">
                          <span className="font-semibold">{s.name}</span>
                          <span className="ml-2 text-xs text-slate-500">
                            ({(s.periods || []).map((p: any) => p.name).join(', ')})
                          </span>
                        </div>
                        <div className="flex items-center gap-2 shrink-0">
                          <button
                            type="button"
                            title="Edit Session"
                            className="p-1 text-slate-400 hover:text-royal-600 rounded"
                            onClick={() => setEditingSess({ id: s.id, name: s.name })}
                          >
                            <Pencil className="h-3.5 w-3.5" />
                          </button>
                          <button
                            type="button"
                            title="Delete Session"
                            className="p-1 text-slate-400 hover:text-rose-600 rounded"
                            onClick={async () => {
                              if (!confirm(`Delete session ${s.name}?`)) return;
                              try {
                                await apiRequest(`/institutions/${instId}/academic/sessions/${s.id}`, { method: 'DELETE' });
                                qc.invalidateQueries({ queryKey: ['sessions', instId] });
                                notify('Academic session deleted.');
                              } catch (err: any) {
                                notify(err.message);
                              }
                            }}
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </button>
                        </div>
                      </>
                    )}
                  </li>
                ))}
              </ul>
            </div>

            {/* 5. Courses / Subjects / Modules */}
            <div className="card p-6 space-y-4 lg:col-span-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="font-bold text-slate-900 dark:text-white">
                  {struct.course_plural} ({courses.length})
                </h2>
                {isInstAdmin && (
                  <button
                    type="button"
                    onClick={() => setShowQuickLecturer((v) => !v)}
                    className="btn-secondary text-xs py-1 px-2.5"
                  >
                    <UserPlus className="h-3.5 w-3.5" />
                    {showQuickLecturer ? 'Close Add Lecturer' : '+ Quick Add Lecturer'}
                  </button>
                )}
              </div>

              {showQuickLecturer && (
                <form
                  className="p-3 rounded-lg border border-royal-500/30 bg-royal-500/5 grid sm:grid-cols-3 gap-2"
                  onSubmit={async (e) => {
                    e.preventDefault();
                    try {
                      const res = await apiRequest(`/institutions/${instId}/staff`, {
                        method: 'POST',
                        body: JSON.stringify({
                          full_name: quickLecturerForm.full_name,
                          email: quickLecturerForm.email,
                          role: 'lecturer',
                        }),
                      });
                      await qc.invalidateQueries({ queryKey: ['staff', instId] });
                      setCourseForm((prev) => ({ ...prev, lecturer_user_id: res.user_id }));
                      setQuickLecturerForm({ full_name: '', email: '' });
                      setShowQuickLecturer(false);
                      notify(`Lecturer ${res.full_name} added and selected.${res.temporary_password ? ` Temp password: ${res.temporary_password}` : ''}`);
                    } catch (err: any) {
                      notify(err.message);
                    }
                  }}
                >
                  <input
                    required
                    placeholder="Lecturer Full Name"
                    className="input text-xs"
                    value={quickLecturerForm.full_name}
                    onChange={(e) => setQuickLecturerForm({ ...quickLecturerForm, full_name: e.target.value })}
                  />
                  <input
                    required
                    type="email"
                    placeholder="Lecturer Email"
                    className="input text-xs"
                    value={quickLecturerForm.email}
                    onChange={(e) => setQuickLecturerForm({ ...quickLecturerForm, email: e.target.value })}
                  />
                  <button type="submit" className="btn-primary text-xs">Save & Select Lecturer</button>
                </form>
              )}

              <form
                className="grid sm:grid-cols-3 gap-2.5"
                onSubmit={async (e) => {
                  e.preventDefault();
                  try {
                    await apiRequest(`/institutions/${instId}/academic/courses`, {
                      method: 'POST',
                      body: JSON.stringify({
                        department_id: courseForm.department_id || departments[0]?.id,
                        programme_id: courseForm.programme_id || undefined,
                        code: courseForm.code,
                        title: courseForm.title,
                        credit_units: struct.use_credit_units ? Number(courseForm.credit_units) : 1.0,
                        level: courseForm.level,
                        lecturer_user_id: courseForm.lecturer_user_id || undefined,
                      }),
                    });
                    setCourseForm({ ...courseForm, code: '', title: '' });
                    qc.invalidateQueries({ queryKey: ['courses', instId] });
                    qc.invalidateQueries({ queryKey: ['inst-hierarchy', instId] });
                    notify(`${struct.course_singular} created.`);
                  } catch (err: any) {
                    notify(err.message);
                  }
                }}
              >
                <select
                  className="input text-xs"
                  value={courseForm.department_id}
                  onChange={(e) => setCourseForm({ ...courseForm, department_id: e.target.value, programme_id: '' })}
                >
                  <option value="">{struct.subdivision_singular} (Default: {departments[0]?.code || 'None'})</option>
                  {departments.map((d: any) => (
                    <option key={d.id} value={d.id}>{d.code} — {d.name}</option>
                  ))}
                </select>
                <input required placeholder="Course Code (e.g. CSC 301)" className="input uppercase text-xs" value={courseForm.code} onChange={(e) => setCourseForm({ ...courseForm, code: e.target.value })} />
                <input required placeholder={`${struct.course_singular} Title`} className="input text-xs" value={courseForm.title} onChange={(e) => setCourseForm({ ...courseForm, title: e.target.value })} />
                <select className="input text-xs" value={courseForm.level} onChange={(e) => setCourseForm({ ...courseForm, level: e.target.value })}>
                  {struct.level_options.map((lvl) => (
                    <option key={lvl} value={lvl}>{struct.level_singular} {lvl}</option>
                  ))}
                </select>
                <select
                  className="input text-xs"
                  value={courseForm.lecturer_user_id}
                  disabled={!canAllocateLecturers}
                  title={!canAllocateLecturers ? 'In tertiary institutions, course allocation is managed by the Head of Department (HOD) or Institution Admin.' : undefined}
                  onChange={(e) => setCourseForm({ ...courseForm, lecturer_user_id: e.target.value })}
                >
                  <option value="">
                    {canAllocateLecturers ? 'Assign Lecturer (Optional)' : 'Lecturer Allocated by HOD'}
                  </option>
                  {[...staff]
                    .sort((a: any, b: any) => (a.role === 'lecturer' || a.role === 'hod' ? -1 : b.role === 'lecturer' || b.role === 'hod' ? 1 : 0))
                    .map((st: any) => (
                      <option key={st.user_id} value={st.user_id}>
                        {st.full_name}{st.role !== 'lecturer' ? ` (${st.role === 'hod' ? 'HOD' : st.role.replace('_', ' ')})` : ''}
                      </option>
                    ))}
                </select>
                {struct.use_credit_units ? (
                  <div className="flex gap-2">
                    <input required type="number" step="0.5" placeholder="Units" className="input text-xs w-20" value={courseForm.credit_units} onChange={(e) => setCourseForm({ ...courseForm, credit_units: e.target.value })} />
                    <button className="btn-primary text-xs flex-1">Add {struct.course_singular}</button>
                  </div>
                ) : (
                  <button className="btn-primary text-xs">Add {struct.course_singular}</button>
                )}
              </form>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="text-xs uppercase text-slate-500 border-b border-slate-200 dark:border-slate-800">
                    <tr>
                      <th className="py-2">Code</th>
                      <th className="py-2">Title</th>
                      <th className="py-2">{struct.subdivision_singular}</th>
                      {struct.use_credit_units && <th className="py-2">Units</th>}
                      <th className="py-2">{struct.level_singular}</th>
                      <th className="py-2">Assigned Lecturer</th>
                      <th className="py-2 text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                    {courses.map((c: any) => {
                      const dept = departments.find((d: any) => d.id === c.department_id);
                      const isEditing = editingCourse?.id === c.id;
                      return (
                        <tr key={c.id}>
                          {isEditing && editingCourse ? (
                            <>
                              <td className="py-2 pr-2">
                                <input
                                  className="input py-1 text-xs font-mono uppercase w-28"
                                  value={editingCourse.code}
                                  onChange={(e) => setEditingCourse((prev) => (prev ? { ...prev, code: e.target.value } : null))}
                                />
                              </td>
                              <td className="py-2 pr-2">
                                <input
                                  className="input py-1 text-xs min-w-[160px]"
                                  value={editingCourse.title}
                                  onChange={(e) => setEditingCourse((prev) => (prev ? { ...prev, title: e.target.value } : null))}
                                />
                              </td>
                              <td className="py-2 pr-2">
                                <select
                                  className="input py-1 text-xs w-36"
                                  value={editingCourse.department_id}
                                  onChange={(e) => setEditingCourse((prev) => (prev ? { ...prev, department_id: e.target.value } : null))}
                                >
                                  {departments.map((d: any) => (
                                    <option key={d.id} value={d.id}>{d.code} — {d.name}</option>
                                  ))}
                                </select>
                              </td>
                              {struct.use_credit_units && (
                                <td className="py-2 pr-2">
                                  <input
                                    type="number"
                                    step="0.5"
                                    className="input py-1 text-xs w-16"
                                    value={editingCourse.credit_units}
                                    onChange={(e) => setEditingCourse((prev) => (prev ? { ...prev, credit_units: e.target.value } : null))}
                                  />
                                </td>
                              )}
                              <td className="py-2 pr-2">
                                <select
                                  className="input py-1 text-xs w-28"
                                  value={editingCourse.level}
                                  onChange={(e) => setEditingCourse((prev) => (prev ? { ...prev, level: e.target.value } : null))}
                                >
                                  {struct.level_options.map((lvl) => (
                                    <option key={lvl} value={lvl}>{struct.level_singular} {lvl}</option>
                                  ))}
                                </select>
                              </td>
                              <td className="py-2 pr-2 text-xs text-slate-400">
                                {c.lecturer_name || 'Unassigned'}
                              </td>
                              <td className="py-2 text-right whitespace-nowrap">
                                <button
                                  type="button"
                                  title="Save"
                                  className="p-1.5 text-emerald-600 hover:bg-emerald-500/10 rounded"
                                  onClick={async () => {
                                    if (!editingCourse) return;
                                    try {
                                      await apiRequest(`/institutions/${instId}/academic/courses/${c.id}`, {
                                        method: 'PATCH',
                                        body: JSON.stringify({
                                          department_id: editingCourse.department_id || undefined,
                                          code: editingCourse.code,
                                          title: editingCourse.title,
                                          credit_units: Number(editingCourse.credit_units),
                                          level: editingCourse.level,
                                        }),
                                      });
                                      setEditingCourse(null);
                                      qc.invalidateQueries({ queryKey: ['courses', instId] });
                                      qc.invalidateQueries({ queryKey: ['inst-hierarchy', instId] });
                                      notify(`${struct.course_singular} updated.`);
                                    } catch (err: any) {
                                      notify(err.message);
                                    }
                                  }}
                                >
                                  <Check className="h-4 w-4" />
                                </button>
                                <button
                                  type="button"
                                  title="Cancel"
                                  className="p-1.5 text-slate-400 hover:text-slate-600 rounded"
                                  onClick={() => setEditingCourse(null)}
                                >
                                  <X className="h-4 w-4" />
                                </button>
                              </td>
                            </>
                          ) : (
                            <>
                              <td className="py-2 font-mono font-semibold">{c.code}</td>
                              <td className="py-2">{c.title}</td>
                              <td className="py-2 text-xs text-slate-500">{dept ? `${dept.name} (${dept.code})` : '—'}</td>
                              {struct.use_credit_units && <td className="py-2">{c.credit_units}</td>}
                              <td className="py-2">{c.level}</td>
                              <td className="py-2">
                                <select
                                  className="input text-xs py-1 w-48"
                                  value={c.lecturer_user_id || ''}
                                  disabled={!canAllocateLecturers}
                                  title={!canAllocateLecturers ? 'In tertiary institutions, course allocation is managed by the Head of Department (HOD) or Institution Admin.' : undefined}
                                  onChange={async (e) => {
                                    try {
                                      await apiRequest(`/institutions/${instId}/academic/courses/${c.id}`, {
                                        method: 'PATCH',
                                        body: JSON.stringify({ lecturer_user_id: e.target.value || null }),
                                      });
                                      qc.invalidateQueries({ queryKey: ['courses', instId] });
                                      qc.invalidateQueries({ queryKey: ['inst-hierarchy', instId] });
                                      notify(`Updated lecturer assignment for ${c.code}.`);
                                    } catch (err: any) {
                                      notify(err.message);
                                    }
                                  }}
                                >
                                  <option value="">Unassigned</option>
                                  {[...staff]
                                    .sort((a: any, b: any) => (a.role === 'lecturer' || a.role === 'hod' ? -1 : b.role === 'lecturer' || b.role === 'hod' ? 1 : 0))
                                    .map((st: any) => (
                                      <option key={st.user_id} value={st.user_id}>
                                        {st.full_name}{st.role !== 'lecturer' ? ` (${st.role === 'hod' ? 'HOD' : st.role.replace('_', ' ')})` : ''}
                                      </option>
                                    ))}
                                </select>
                              </td>
                              <td className="py-2 text-right whitespace-nowrap">
                                <button
                                  type="button"
                                  title={`Edit ${struct.course_singular}`}
                                  className="p-1.5 text-slate-400 hover:text-royal-600 rounded"
                                  onClick={() =>
                                    setEditingCourse({
                                      id: c.id,
                                      department_id: c.department_id || '',
                                      code: c.code,
                                      title: c.title,
                                      credit_units: String(c.credit_units ?? 3),
                                      level: c.level || struct.level_options[0] || '100',
                                    })
                                  }
                                >
                                  <Pencil className="h-3.5 w-3.5" />
                                </button>
                                <button
                                  type="button"
                                  title={`Delete ${struct.course_singular}`}
                                  className="p-1.5 text-slate-400 hover:text-rose-600 rounded"
                                  onClick={async () => {
                                    try {
                                      await apiRequest(`/institutions/${instId}/academic/courses/${c.id}`, {
                                        method: 'DELETE',
                                      });
                                      qc.invalidateQueries({ queryKey: ['courses', instId] });
                                      qc.invalidateQueries({ queryKey: ['inst-hierarchy', instId] });
                                      notify(`${struct.course_singular} deleted.`);
                                    } catch (err: any) {
                                      notify(err.message);
                                    }
                                  }}
                                >
                                  <Trash2 className="h-3.5 w-3.5" />
                                </button>
                              </td>
                            </>
                          )}
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        </div>
      )}

      {activeTab === 'students' && (
        <div className="space-y-6">
          <div className="grid gap-6 lg:grid-cols-2">
            <div className="card p-6 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="font-bold text-slate-900 dark:text-white flex items-center gap-2">
                  <UserPlus className="h-4 w-4 text-royal-600" /> Register Student
                </h2>
                {struct.use_programmes && (
                  <button
                    type="button"
                    onClick={() => setShowQuickProg((v) => !v)}
                    className="btn-secondary text-xs py-1 px-2.5"
                  >
                    {showQuickProg ? 'Close' : `+ Quick Add ${struct.programme_singular}`}
                  </button>
                )}
              </div>

              {showQuickProg && struct.use_programmes && (
                <form
                  className="p-3 rounded-lg border border-royal-500/30 bg-royal-500/5 grid sm:grid-cols-3 gap-2"
                  onSubmit={async (e) => {
                    e.preventDefault();
                    try {
                      const created = await apiRequest(`/institutions/${instId}/academic/programmes`, {
                        method: 'POST',
                        body: JSON.stringify({
                          department_id: stuForm.department_id || departments[0]?.id || undefined,
                          name: quickProgForm.name,
                          code: quickProgForm.code,
                          degree_type: 'B.Sc.',
                          duration_years: 4,
                          min_credits_graduation: 120,
                        }),
                      });
                      await qc.invalidateQueries({ queryKey: ['programmes', instId] });
                      await qc.invalidateQueries({ queryKey: ['inst-hierarchy', instId] });
                      setStuForm((prev) => ({
                        ...prev,
                        department_id: prev.department_id || departments[0]?.id || '',
                        programme_id: created.id,
                      }));
                      setQuickProgForm({ name: '', code: '' });
                      setShowQuickProg(false);
                      notify(`${struct.programme_singular} "${created.name}" created and selected.`);
                    } catch (err: any) {
                      notify(err.message);
                    }
                  }}
                >
                  <input
                    required
                    placeholder={`${struct.programme_singular} Name (e.g. B.Sc. Computer Science)`}
                    className="input text-xs"
                    value={quickProgForm.name}
                    onChange={(e) => setQuickProgForm({ ...quickProgForm, name: e.target.value })}
                  />
                  <input
                    required
                    placeholder="Code (e.g. BSCS)"
                    className="input text-xs uppercase"
                    value={quickProgForm.code}
                    onChange={(e) => setQuickProgForm({ ...quickProgForm, code: e.target.value })}
                  />
                  <button type="submit" className="btn-primary text-xs">Save & Select</button>
                </form>
              )}

              <form
                className="grid sm:grid-cols-2 gap-3"
                onSubmit={async (e) => {
                  e.preventDefault();
                  try {
                    await apiRequest(`/institutions/${instId}/students`, {
                      method: 'POST',
                      body: JSON.stringify({
                        student_number: stuForm.student_number,
                        full_name: stuForm.full_name,
                        email: stuForm.email,
                        faculty_id: stuForm.faculty_id || undefined,
                        department_id: stuForm.department_id || undefined,
                        programme_id: stuForm.programme_id || undefined,
                        current_level: stuForm.current_level,
                        admission_year: Number(stuForm.admission_year) || 2026,
                      }),
                    });
                    setStuForm({ ...stuForm, student_number: '', full_name: '', email: '' });
                    qc.invalidateQueries({ queryKey: ['students', instId] });
                    qc.invalidateQueries({ queryKey: ['inst-hierarchy', instId] });
                    notify('Student registered and placed in institutional hierarchy.');
                  } catch (err: any) {
                    notify(err.message);
                  }
                }}
              >
                <input required placeholder={struct.student_id_label} className="input text-xs" value={stuForm.student_number} onChange={(e) => setStuForm({ ...stuForm, student_number: e.target.value })} />
                <input required placeholder="Full Name" className="input text-xs" value={stuForm.full_name} onChange={(e) => setStuForm({ ...stuForm, full_name: e.target.value })} />
                <input required type="email" placeholder="Official / Student Email" className="input text-xs" value={stuForm.email} onChange={(e) => setStuForm({ ...stuForm, email: e.target.value })} />
                <input required type="number" placeholder="Admission Year" className="input text-xs" value={stuForm.admission_year} onChange={(e) => setStuForm({ ...stuForm, admission_year: e.target.value })} />

                {struct.use_faculties && (
                  <select
                    required={faculties.length > 0 && !stuForm.department_id && !stuForm.programme_id}
                    className="input text-xs"
                    value={stuForm.faculty_id}
                    onChange={(e) => setStuForm({ ...stuForm, faculty_id: e.target.value, department_id: '', programme_id: '' })}
                  >
                    <option value="">Select {struct.division_singular}</option>
                    {faculties.map((f: any) => (
                      <option key={f.id} value={f.id}>{f.name} ({f.code})</option>
                    ))}
                  </select>
                )}

                {struct.use_departments && (
                  <select
                    required={departments.length > 0 && !stuForm.programme_id}
                    className="input text-xs"
                    value={stuForm.department_id}
                    onChange={(e) => {
                      const deptId = e.target.value;
                      const dept = departments.find((d: any) => d.id === deptId);
                      setStuForm({
                        ...stuForm,
                        department_id: deptId,
                        faculty_id: dept?.faculty_id || stuForm.faculty_id,
                        programme_id: '',
                      });
                    }}
                  >
                    <option value="">Select {struct.subdivision_singular}</option>
                    {departments
                      .filter((d: any) => !stuForm.faculty_id || d.faculty_id === stuForm.faculty_id)
                      .map((d: any) => (
                        <option key={d.id} value={d.id}>{d.name} ({d.code})</option>
                      ))}
                  </select>
                )}

                {struct.use_programmes && (
                  <select
                    className="input text-xs"
                    value={stuForm.programme_id}
                    onChange={(e) => {
                      const progId = e.target.value;
                      const prog = programmes.find((p: any) => p.id === progId);
                      const dept = prog?.department_id ? departments.find((d: any) => d.id === prog.department_id) : null;
                      setStuForm({
                        ...stuForm,
                        programme_id: progId,
                        department_id: prog?.department_id || stuForm.department_id,
                        faculty_id: dept?.faculty_id || stuForm.faculty_id,
                      });
                    }}
                  >
                    <option value="">
                      {programmes.length === 0
                        ? `No ${struct.programme_plural} yet (click + Quick Add above)`
                        : `Select ${struct.programme_singular} (Optional)`}
                    </option>
                    {(() => {
                      const matching = programmes.filter(
                        (p: any) => !stuForm.department_id || !p.department_id || p.department_id === stuForm.department_id
                      );
                      const listToShow = matching.length > 0 ? matching : programmes;
                      return listToShow.map((p: any) => {
                        const d = departments.find((dep: any) => dep.id === p.department_id);
                        return (
                          <option key={p.id} value={p.id}>
                            {p.name} ({p.code}){stuForm.department_id && p.department_id !== stuForm.department_id && d ? ` — ${d.code}` : ''}
                          </option>
                        );
                      });
                    })()}
                  </select>
                )}

                <select
                  className="input text-xs"
                  value={stuForm.current_level}
                  onChange={(e) => setStuForm({ ...stuForm, current_level: e.target.value })}
                >
                  {struct.level_options.map((lvl) => (
                    <option key={lvl} value={lvl}>{struct.level_singular}: {lvl}</option>
                  ))}
                </select>

                <button className="btn-primary sm:col-span-2 text-xs">Register Student</button>
              </form>
            </div>

            <div className="card p-6 space-y-4">
              <div className="flex items-center justify-between gap-2">
                <h2 className="font-bold text-slate-900 dark:text-white flex items-center gap-2">
                  <Upload className="h-4 w-4 text-royal-600" /> Structured Bulk Import (CSV / XLSX)
                </h2>
                <button type="button" onClick={downloadStudentTemplate} className="btn-secondary text-xs py-1 px-2.5">
                  <Download className="h-3.5 w-3.5" /> CSV Template
                </button>
              </div>
              <p className="text-xs text-slate-500">
                Supports hierarchy codes so imported students map straight into their {struct.division_singular.toLowerCase()} &{' '}
                {struct.subdivision_singular.toLowerCase()}:{' '}
                <code>student_number, full_name, email, current_level, admission_year, faculty_code, department_code, programme_code</code>
              </p>
              <input type="file" accept=".csv,.xlsx" onChange={handleBulkPreview} className="input text-xs" />
              {importPreview && (
                <div className="rounded-lg bg-slate-50 dark:bg-slate-800/70 p-3 text-xs space-y-2">
                  <p>
                    Total: <b>{importPreview.total_rows}</b> • Valid: <b className="text-emerald-600">{importPreview.valid_count}</b> • Errors:{' '}
                    <b className="text-rose-600">{importPreview.error_count}</b>
                  </p>
                  {importPreview.valid_count > 0 && (
                    <button type="button" onClick={commitImport} className="btn-primary text-xs">
                      Confirm & Import {importPreview.valid_count} Students
                    </button>
                  )}
                </div>
              )}
            </div>
          </div>

          <div className="card p-6 space-y-4 overflow-x-auto">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h2 className="font-bold text-slate-900 dark:text-white">
                Enrolled Students ({filteredStudentsList.length} of {students.length})
              </h2>
              <div className="flex flex-wrap gap-2">
                {struct.use_faculties && (
                  <select className="input w-auto text-xs" value={stuFilterFac} onChange={(e) => { setStuFilterFac(e.target.value); setStuFilterDept(''); }}>
                    <option value="">All {struct.division_plural}</option>
                    {faculties.map((f: any) => (
                      <option key={f.id} value={f.id}>{f.code} — {f.name}</option>
                    ))}
                  </select>
                )}
                {struct.use_departments && (
                  <select className="input w-auto text-xs" value={stuFilterDept} onChange={(e) => setStuFilterDept(e.target.value)}>
                    <option value="">All {struct.subdivision_plural}</option>
                    {departments
                      .filter((d: any) => !stuFilterFac || d.faculty_id === stuFilterFac)
                      .map((d: any) => (
                        <option key={d.id} value={d.id}>{d.code} — {d.name}</option>
                      ))}
                  </select>
                )}
                <select className="input w-auto text-xs" value={stuFilterLevel} onChange={(e) => setStuFilterLevel(e.target.value)}>
                  <option value="">All {struct.level_plural}</option>
                  {struct.level_options.map((lvl) => (
                    <option key={lvl} value={lvl}>{struct.level_singular} {lvl}</option>
                  ))}
                </select>
              </div>
            </div>

            <table className="w-full text-left text-sm">
              <thead className="text-xs uppercase text-slate-500 border-b border-slate-200 dark:border-slate-800">
                <tr>
                  <th className="py-2">{struct.student_id_label}</th>
                  <th className="py-2">Full Name</th>
                  <th className="py-2">{struct.division_singular} / {struct.subdivision_singular}</th>
                  <th className="py-2">{struct.level_singular}</th>
                  <th className="py-2">Status</th>
                  <th className="py-2 text-right">Academic Record</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                {filteredStudentsList.map((s: any) => (
                  <tr key={s.id}>
                    <td className="py-2.5 font-mono font-semibold text-xs">{s.student_number}</td>
                    <td className="py-2.5 font-medium">{s.full_name}</td>
                    <td className="py-2.5 text-xs text-slate-500">
                      {[s.faculty_code, s.department_name || s.department_code, s.programme_code].filter(Boolean).join(' › ') || 'Unassigned'}
                    </td>
                    <td className="py-2.5 text-xs font-semibold">{s.current_level}</td>
                    <td className="py-2.5"><StatusBadge status={s.status} /></td>
                    <td className="py-2.5 text-right">
                      <button
                        type="button"
                        onClick={() => openStudentInExplorer(s.id)}
                        className="btn-secondary text-xs py-1 px-2.5"
                      >
                        View Record & Transcript →
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {activeTab === 'results' && (
        <div className="space-y-6">
          <div className="card p-6 space-y-4">
            <div>
              <h2 className="font-bold text-slate-900 dark:text-white">
                Collect Examination Scores (Scoped by Administrative Unit)
              </h2>
              <p className="text-xs text-slate-500">
                Filter by {struct.division_singular.toLowerCase()} and {struct.subdivision_singular.toLowerCase()} to narrow down the {struct.course_plural.toLowerCase()} and enrolled students.
              </p>
            </div>

            <div className="grid sm:grid-cols-3 gap-3 pb-3 border-b border-slate-100 dark:border-slate-800">
              {struct.use_faculties && (
                <select
                  className="input text-xs"
                  value={entryScope.faculty_id}
                  onChange={(e) => {
                    setEntryScope({ ...entryScope, faculty_id: e.target.value, department_id: '' });
                    setScoreForm({ ...scoreForm, course_id: '', student_id: '' });
                  }}
                >
                  <option value="">All {struct.division_plural}</option>
                  {faculties.map((f: any) => (
                    <option key={f.id} value={f.id}>{f.code} — {f.name}</option>
                  ))}
                </select>
              )}
              {struct.use_departments && (
                <select
                  className="input text-xs"
                  value={entryScope.department_id}
                  onChange={(e) => {
                    setEntryScope({ ...entryScope, department_id: e.target.value });
                    setScoreForm({ ...scoreForm, course_id: '', student_id: '' });
                  }}
                >
                  <option value="">All {struct.subdivision_plural}</option>
                  {scopedEntryDepts.map((d: any) => (
                    <option key={d.id} value={d.id}>{d.code} — {d.name}</option>
                  ))}
                </select>
              )}
              <select
                className="input text-xs"
                value={entryScope.level}
                onChange={(e) => {
                  setEntryScope({ ...entryScope, level: e.target.value });
                  setScoreForm({ ...scoreForm, student_id: '' });
                }}
              >
                <option value="">All {struct.level_plural}</option>
                {struct.level_options.map((lvl) => (
                  <option key={lvl} value={lvl}>{struct.level_singular} {lvl}</option>
                ))}
              </select>
            </div>

            <form
              className="grid sm:grid-cols-6 gap-3"
              onSubmit={async (e) => {
                e.preventDefault();
                const selPeriod = allPeriods.find((p: any) => p.id === scoreForm.period_id);
                await apiRequest(`/institutions/${instId}/results`, {
                  method: 'POST',
                  body: JSON.stringify({
                    student_id: scoreForm.student_id,
                    course_id: scoreForm.course_id,
                    session_id: selPeriod?.session_id || sessions[0]?.id,
                    period_id: scoreForm.period_id,
                    ca_score: Number(scoreForm.ca_score),
                    exam_score: Number(scoreForm.exam_score),
                  }),
                });
                qc.invalidateQueries({ queryKey: ['results', instId] });
                qc.invalidateQueries({ queryKey: ['inst-hierarchy', instId] });
                notify('Draft result saved and graded.');
              }}
            >
              <select required className="input text-xs" value={scoreForm.course_id} onChange={(e) => setScoreForm({ ...scoreForm, course_id: e.target.value })}>
                <option value="">Select {struct.course_singular} ({scopedEntryCourses.length})</option>
                {scopedEntryCourses.map((c: any) => (
                  <option key={c.id} value={c.id}>{c.code} — {c.title}</option>
                ))}
              </select>
              <select required className="input text-xs" value={scoreForm.student_id} onChange={(e) => setScoreForm({ ...scoreForm, student_id: e.target.value })}>
                <option value="">Select Student ({scopedEntryStudents.length})</option>
                {scopedEntryStudents.map((s: any) => (
                  <option key={s.id} value={s.id}>{s.student_number} — {s.full_name}</option>
                ))}
              </select>
              <select required className="input text-xs" value={scoreForm.period_id} onChange={(e) => setScoreForm({ ...scoreForm, period_id: e.target.value })}>
                <option value="">Select {struct.period_type === 'term' ? 'Term' : 'Semester'}</option>
                {allPeriods.map((p: any) => (
                  <option key={p.id} value={p.id}>{p.label}</option>
                ))}
              </select>
              <input required type="number" min="0" max="40" placeholder="CA" className="input text-xs" value={scoreForm.ca_score} onChange={(e) => setScoreForm({ ...scoreForm, ca_score: e.target.value })} />
              <input required type="number" min="0" max="100" placeholder="Exam" className="input text-xs" value={scoreForm.exam_score} onChange={(e) => setScoreForm({ ...scoreForm, exam_score: e.target.value })} />
              <button className="btn-primary text-xs">Save Score</button>
            </form>
          </div>

          <div className="card p-6 space-y-4 overflow-x-auto">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex flex-wrap items-center gap-2">
                <h2 className="font-bold text-slate-900 dark:text-white">
                  Result Approval Pipeline ({filteredPipelineResults.length} of {results.length})
                </h2>
                {filteredPipelineResults.some((r: any) => r.status === 'draft') && (
                  <button
                    type="button"
                    onClick={() =>
                      runResultAction(
                        `/institutions/${instId}/results/submit`,
                        { result_ids: filteredPipelineResults.filter((r: any) => r.status === 'draft').map((r: any) => r.id) },
                        'All draft results submitted for review.'
                      )
                    }
                    className="btn-secondary text-xs py-1 px-2.5"
                  >
                    Submit All Drafts
                  </button>
                )}
                {filteredPipelineResults.some((r: any) => r.status === 'registrar_approved' || r.status === 'exam_officer_approved') && (
                  <button
                    type="button"
                    onClick={() =>
                      runResultAction(
                        `/institutions/${instId}/results/publish`,
                        {
                          result_ids: filteredPipelineResults
                            .filter((r: any) => r.status === 'registrar_approved' || r.status === 'exam_officer_approved')
                            .map((r: any) => r.id),
                        },
                        'All approved results published!'
                      )
                    }
                    className="btn-primary text-xs py-1 px-2.5"
                  >
                    Publish All Approved
                  </button>
                )}
              </div>
              <div className="flex flex-wrap gap-2">
                {struct.use_faculties && (
                  <select className="input w-auto text-xs" value={resFilterFac} onChange={(e) => { setResFilterFac(e.target.value); setResFilterDept(''); }}>
                    <option value="">All {struct.division_plural}</option>
                    {faculties.map((f: any) => (
                      <option key={f.id} value={f.id}>{f.code} — {f.name}</option>
                    ))}
                  </select>
                )}
                {struct.use_departments && (
                  <select className="input w-auto text-xs" value={resFilterDept} onChange={(e) => setResFilterDept(e.target.value)}>
                    <option value="">All {struct.subdivision_plural}</option>
                    {departments
                      .filter((d: any) => !resFilterFac || d.faculty_id === resFilterFac)
                      .map((d: any) => (
                        <option key={d.id} value={d.id}>{d.code} — {d.name}</option>
                      ))}
                  </select>
                )}
                <select className="input w-auto text-xs" value={resFilterStatus} onChange={(e) => setResFilterStatus(e.target.value)}>
                  <option value="">All Workflow Stages</option>
                  <option value="draft">Draft</option>
                  <option value="submitted">Submitted</option>
                  <option value="exam_officer_approved">Exam Officer Approved</option>
                  <option value="registrar_approved">Registrar Approved</option>
                  <option value="published">Published</option>
                </select>
              </div>
            </div>

            <table className="w-full text-left text-sm">
              <thead className="text-xs uppercase text-slate-500 border-b border-slate-200 dark:border-slate-800">
                <tr>
                  <th className="py-2">Student</th>
                  <th className="py-2">{struct.subdivision_singular}</th>
                  <th className="py-2">{struct.course_singular}</th>
                  <th className="py-2">CA / Exam</th>
                  <th className="py-2">Total / Grade</th>
                  <th className="py-2">Status</th>
                  <th className="py-2">Workflow Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                {filteredPipelineResults.map((r: any) => {
                  const dept = departments.find((d: any) => d.id === r.department_id);
                  return (
                    <tr key={r.id}>
                      <td className="py-2.5">
                        <button
                          type="button"
                          onClick={() => openStudentInExplorer(r.student_id)}
                          className="font-medium text-left hover:text-royal-600 transition"
                        >
                          {r.student_name} <span className="text-xs text-slate-400">({r.student_number})</span>
                        </button>
                      </td>
                      <td className="py-2.5 text-xs text-slate-500">{dept?.code || '—'}</td>
                      <td className="py-2.5 font-mono text-xs">{r.course_code}</td>
                      <td className="py-2.5">{r.ca_score} / {r.exam_score}</td>
                      <td className="py-2.5 font-bold">{r.total_score} ({r.grade})</td>
                      <td className="py-2.5"><StatusBadge status={r.status} /></td>
                      <td className="py-2.5 flex flex-wrap gap-1.5">
                        {r.status === 'draft' && (
                          <button type="button" onClick={() => runResultAction(`/institutions/${instId}/results/submit`, { result_ids: [r.id] }, 'Submitted for review.')} className="btn-secondary text-xs py-1 px-2.5">
                            Submit
                          </button>
                        )}
                        {r.status === 'submitted' && (
                          <button type="button" onClick={() => runResultAction(`/institutions/${instId}/results/${r.id}/review`, { decision: 'approve' }, 'Exam Officer approved.')} className="btn-secondary text-xs py-1 px-2.5">
                            Exam Officer Approve
                          </button>
                        )}
                        {r.status === 'exam_officer_approved' && (
                          <button type="button" onClick={() => runResultAction(`/institutions/${instId}/results/${r.id}/approve`, undefined, 'Registrar approved.')} className="btn-secondary text-xs py-1 px-2.5">
                            Registrar Approve
                          </button>
                        )}
                        {(r.status === 'registrar_approved' || r.status === 'exam_officer_approved') && (
                          <button type="button" onClick={() => runResultAction(`/institutions/${instId}/results/publish`, { result_ids: [r.id] }, 'Result published to student!')} className="btn-primary text-xs py-1 px-2.5">
                            Publish
                          </button>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          {corrections.length > 0 && (
            <div className="card p-6 space-y-3 overflow-x-auto">
              <h3 className="font-bold text-slate-900 dark:text-white text-sm">
                Formal Post-Publication Result Correction Requests ({corrections.length})
              </h3>
              <table className="w-full text-left text-xs">
                <thead className="uppercase text-slate-500 border-b border-slate-200 dark:border-slate-800">
                  <tr>
                    <th className="py-2">Student / {struct.course_singular}</th>
                    <th className="py-2">Current → Proposed Total</th>
                    <th className="py-2">Justification</th>
                    <th className="py-2">Status</th>
                    <th className="py-2 text-right">Registry Decision</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                  {corrections.map((c: any) => (
                    <tr key={c.id}>
                      <td className="py-2 font-medium">{c.student_name} • <span className="font-mono">{c.course_code}</span></td>
                      <td className="py-2">{c.previous?.total_score} → <b>{c.proposed?.total_score}</b></td>
                      <td className="py-2 text-slate-500">{c.justification}</td>
                      <td className="py-2"><StatusBadge status={c.status} /></td>
                      <td className="py-2 text-right space-x-1.5">
                        {c.status === 'pending' && (
                          <>
                            <button
                              type="button"
                              onClick={async () => {
                                await apiRequest(`/institutions/${instId}/results/corrections/${c.id}/decide`, {
                                  method: 'POST',
                                  body: JSON.stringify({ decision: 'approve' }),
                                });
                                qc.invalidateQueries({ queryKey: ['result-corrections', instId] });
                                qc.invalidateQueries({ queryKey: ['results', instId] });
                                notify('Correction approved and version incremented.');
                              }}
                              className="btn-primary text-xs py-1 px-2.5"
                            >
                              Approve
                            </button>
                            <button
                              type="button"
                              onClick={async () => {
                                await apiRequest(`/institutions/${instId}/results/corrections/${c.id}/decide`, {
                                  method: 'POST',
                                  body: JSON.stringify({ decision: 'reject' }),
                                });
                                qc.invalidateQueries({ queryKey: ['result-corrections', instId] });
                                notify('Correction request rejected.');
                              }}
                              className="btn-secondary text-xs py-1 px-2.5"
                            >
                              Reject
                            </button>
                          </>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {activeTab === 'transcripts' && (
        <div className="space-y-6">
          {(user?.role === 'institution_admin' || user?.role === 'registrar') && (
            <div className="card p-6 space-y-4">
              <div>
                <h2 className="font-bold text-slate-900 dark:text-white">
                  Issue Official Transcript Directly by {struct.subdivision_singular} & Student
                </h2>
                <p className="text-xs text-slate-500">
                  Select a {struct.subdivision_singular.toLowerCase()} and student to generate and Ed25519-sign an official PDF transcript immediately.
                </p>
              </div>
              <form
                className="grid sm:grid-cols-5 gap-3"
                onSubmit={async (e) => {
                  e.preventDefault();
                  try {
                    const issued = await apiRequest('/transcripts/issue-direct', {
                      method: 'POST',
                      body: JSON.stringify({
                        student_id: directTrStudent,
                        transcript_type: directTrType,
                        purpose: directTrPurpose,
                      }),
                    });
                    qc.invalidateQueries({ queryKey: ['inst-transcripts', instId] });
                    qc.invalidateQueries({ queryKey: ['inst-analytics', instId] });
                    notify(`Signed transcript ${issued.document_ref} generated!`);
                  } catch (err: any) {
                    notify(err.message);
                  }
                }}
              >
                <select
                  className="input text-xs"
                  value={directTrDept}
                  onChange={(e) => {
                    setDirectTrDept(e.target.value);
                    setDirectTrStudent('');
                  }}
                >
                  <option value="">All {struct.subdivision_plural}</option>
                  {departments.map((d: any) => (
                    <option key={d.id} value={d.id}>{d.code} — {d.name}</option>
                  ))}
                </select>
                <select
                  required
                  className="input text-xs sm:col-span-2"
                  value={directTrStudent}
                  onChange={(e) => setDirectTrStudent(e.target.value)}
                >
                  <option value="">Select Student</option>
                  {students
                    .filter((s: any) => !directTrDept || s.department_id === directTrDept)
                    .map((s: any) => (
                      <option key={s.id} value={s.id}>
                        {s.student_number} — {s.full_name} ({s.department_code || 'Unassigned'})
                      </option>
                    ))}
                </select>
                <select className="input text-xs" value={directTrType} onChange={(e) => setDirectTrType(e.target.value)}>
                  <option value="official">Official Transcript</option>
                  <option value="transfer">Official Transfer Transcript</option>
                  <option value="unofficial">Unofficial</option>
                  <option value="interim">Interim</option>
                  <option value="final">Final</option>
                  <option value="consolidated">Consolidated</option>
                </select>
                <button type="submit" className="btn-primary text-xs">
                  <CheckCircle className="h-3.5 w-3.5" /> Generate & Sign PDF
                </button>
              </form>
            </div>
          )}

          <div className="card p-6 overflow-x-auto">
            <h2 className="font-bold text-slate-900 dark:text-white mb-4">
              Transcript Requests & Issued Registry ({transcriptReqs.length})
            </h2>
            {transcriptReqs.length === 0 ? (
              <p className="text-sm text-slate-500">
                No transcript requests or issued transcripts yet. Use the form above or open any student in Academic Records to issue one.
              </p>
            ) : (
              <table className="w-full text-left text-sm">
                <thead className="text-xs uppercase text-slate-500 border-b border-slate-200 dark:border-slate-800">
                  <tr>
                    <th className="py-2">Student</th>
                    <th className="py-2">Type</th>
                    <th className="py-2">Purpose</th>
                    <th className="py-2">Status</th>
                    <th className="py-2">Verification Code</th>
                    <th className="py-2">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                  {transcriptReqs.map((tr: any) => (
                    <tr key={tr.id}>
                      <td className="py-2.5 font-medium">
                        <button
                          type="button"
                          onClick={() => openStudentInExplorer(tr.student_id)}
                          className="hover:text-royal-600 transition text-left"
                        >
                          {tr.student_name} <span className="text-xs text-slate-400">({tr.student_number})</span>
                        </button>
                      </td>
                      <td className="py-2.5 capitalize">{tr.transcript_type}</td>
                      <td className="py-2.5 text-slate-500">{tr.purpose}</td>
                      <td className="py-2.5"><StatusBadge status={tr.status} /></td>
                      <td className="py-2.5 font-mono text-xs">{tr.verification_code || '—'}</td>
                      <td className="py-2.5 flex flex-wrap gap-1.5">
                        {tr.status === 'pending' ? (
                          <>
                            {tr.payment_status === 'pending' && (
                              <button
                                type="button"
                                onClick={async () => {
                                  await apiRequest(`/transcripts/requests/${tr.id}/waive-fee`, {
                                    method: 'POST',
                                    body: JSON.stringify({ reason: 'Authorized institutional fee waiver' }),
                                  });
                                  qc.invalidateQueries({ queryKey: ['inst-transcripts', instId] });
                                  notify('Transcript fee waived.');
                                }}
                                className="btn-secondary text-xs py-1.5 px-2.5"
                              >
                                Waive Fee
                              </button>
                            )}
                            <button
                              type="button"
                              onClick={async () => {
                                try {
                                  await apiRequest(`/transcripts/requests/${tr.id}/issue`, { method: 'POST' });
                                  qc.invalidateQueries({ queryKey: ['inst-transcripts', instId] });
                                  notify('Official PDF transcript generated & Ed25519 signed!');
                                } catch (err: any) {
                                  notify(err.message);
                                }
                              }}
                              className="btn-primary text-xs py-1.5 px-3"
                            >
                              <CheckCircle className="h-3.5 w-3.5" /> Generate & Sign PDF
                            </button>
                          </>
                        ) : tr.credential_id ? (
                          <button
                            type="button"
                            onClick={() => openSignedCredentialPdf(tr.credential_id)}
                            className="btn-secondary text-xs py-1.5 px-3"
                          >
                            <Download className="h-3.5 w-3.5" /> View / Download PDF
                          </button>
                        ) : null}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        </div>
      )}

      {activeTab === 'verifications' && (
        <div className="card p-6 overflow-x-auto">
          <h2 className="font-bold text-slate-900 dark:text-white mb-4">External Verification Requests</h2>
          <table className="w-full text-left text-sm">
            <thead className="text-xs uppercase text-slate-500 border-b border-slate-200 dark:border-slate-800">
              <tr>
                <th className="py-2">Organization</th>
                <th className="py-2">Document Ref</th>
                <th className="py-2">Student Consent</th>
                <th className="py-2">Status</th>
                <th className="py-2">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {verificationReqs.map((vr: any) => (
                <tr key={vr.id}>
                  <td className="py-2.5 font-medium">{vr.organization_name}</td>
                  <td className="py-2.5 font-mono text-xs">{vr.document_ref}</td>
                  <td className="py-2.5"><StatusBadge status={vr.consent_status} /></td>
                  <td className="py-2.5"><StatusBadge status={vr.verification_status} /></td>
                  <td className="py-2.5">
                    {vr.consent_status === 'approved' && vr.verification_status === 'pending' && (
                      <button
                        type="button"
                        onClick={async () => {
                          await apiRequest(`/verifications/requests/${vr.id}/complete`, {
                            method: 'POST',
                            body: JSON.stringify({ verification_status: 'verified', notes: 'Confirmed by Registrar' }),
                          });
                          qc.invalidateQueries({ queryKey: ['inst-verifications', instId] });
                          notify('Verification completed & employer notified.');
                        }}
                        className="btn-primary text-xs py-1 px-2.5"
                      >
                        Confirm Verified
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {activeTab === 'staff' && (
        <div className="space-y-6">
          <div className="card p-6">
            <h2 className="font-bold text-slate-900 dark:text-white mb-3">Add Academic / Administrative Staff</h2>
            <form
              className="grid sm:grid-cols-5 gap-3"
              onSubmit={async (e) => {
                e.preventDefault();
                try {
                  const res = await apiRequest(`/institutions/${instId}/staff`, {
                    method: 'POST',
                    body: JSON.stringify({
                      ...staffForm,
                      department_id: staffForm.department_id || null,
                    }),
                  });
                  setStaffForm({ full_name: '', email: '', role: 'lecturer', department_id: '' });
                  qc.invalidateQueries({ queryKey: ['staff', instId] });
                  notify(`Staff added.${res.temporary_password ? ` Temp password: ${res.temporary_password}` : ''}`);
                } catch (err: any) {
                  notify(err.message);
                }
              }}
            >
              <input required placeholder="Full Name" className="input" value={staffForm.full_name} onChange={(e) => setStaffForm({ ...staffForm, full_name: e.target.value })} />
              <input required type="email" placeholder="Official Email" className="input" value={staffForm.email} onChange={(e) => setStaffForm({ ...staffForm, email: e.target.value })} />
              <select className="input" value={staffForm.role} onChange={(e) => setStaffForm({ ...staffForm, role: e.target.value })}>
                {creatableStaffRoles.map((opt) => (
                  <option key={opt.value} value={opt.value}>{opt.label}</option>
                ))}
              </select>
              <select
                className="input"
                value={staffForm.department_id}
                onChange={(e) => setStaffForm({ ...staffForm, department_id: e.target.value })}
              >
                <option value="">All {struct.subdivision_plural} (Unscoped)</option>
                {departments.map((d: any) => (
                  <option key={d.id} value={d.id}>{d.code} — {d.name}</option>
                ))}
              </select>
              <button className="btn-primary">Add Staff</button>
            </form>
          </div>
          <div className="card p-6">
            <ul className="divide-y divide-slate-200 dark:divide-slate-800 text-sm">
              {staff.map((st: any) => {
                const staffDept = departments.find((d: any) => d.id === st.department_id);
                return (
                  <li key={st.membership_id} className="py-2.5 flex justify-between items-center">
                    <div>
                      <p className="font-semibold">
                        {st.full_name}
                        {staffDept && (
                          <span className="ml-2 text-xs font-normal text-slate-500">({staffDept.code} — {staffDept.name})</span>
                        )}
                      </p>
                      <p className="text-xs text-slate-500">{st.email}</p>
                    </div>
                    <StatusBadge status={st.role} />
                  </li>
                );
              })}
            </ul>
          </div>
        </div>
      )}

      {activeTab === 'billing' && (
        <div className="space-y-4">
          <div className="rounded-xl border border-royal-500/25 bg-royal-500/5 px-4 py-3 text-xs text-slate-600 dark:text-slate-300">
            Showing institutional plans localized for <b>{activeInst.country}</b> ({plans[0]?.display_currency || activeInst.currency}).
          </div>
          <div className="grid gap-5 md:grid-cols-3">
            {plans.map((p: any) => (
              <div key={p.id} className="card p-6 flex flex-col justify-between">
                <div>
                  <h3 className="font-bold text-lg">{p.name}</h3>
                  <p className="mt-2 text-2xl font-extrabold">
                    {p.display_symbol || `${p.currency} `}
                    {Number(p.display_amount ?? p.price_amount).toLocaleString()}
                    <span className="text-xs font-normal text-slate-500">
                      {' '}({p.display_currency || p.currency}) / {p.billing_interval}
                    </span>
                  </p>
                  <ul className="mt-4 space-y-1.5 text-xs text-slate-600 dark:text-slate-300">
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
                          institution_id: instId,
                          country: activeInst.country,
                          localize_currency: true,
                        }),
                      });
                      if (res.mode === 'live' && res.checkout_url) {
                        window.location.href = res.checkout_url;
                      } else {
                        navigate(`/billing/checkout?provider=${res.provider}&ref=${res.provider_reference}`);
                      }
                    } catch (err: any) {
                      notify(err?.message || 'Unable to start payment checkout.');
                    } finally {
                      setCheckingOutPlan(null);
                    }
                  }}
                  className="btn-primary mt-6 w-full disabled:opacity-60"
                >
                  {checkingOutPlan === p.code ? 'Starting checkout...' : `Subscribe (${p.display_currency || p.currency})`}
                </button>
              </div>
            ))}
          </div>
        </div>
      )}

      {activeTab === 'integrations' && (
        <div className="space-y-6">
          <div className="card p-6 space-y-3">
            <h2 className="font-bold text-slate-900 dark:text-white">Export Institutional Academic Reports</h2>
            <p className="text-xs text-slate-500">Download official result & enrollment datasets in CSV, Excel, or PDF format.</p>
            <div className="flex flex-wrap gap-2 pt-1">
              <button type="button" onClick={() => downloadReport('csv')} className="btn-secondary text-xs">
                <Download className="h-3.5 w-3.5" /> Export CSV
              </button>
              <button type="button" onClick={() => downloadReport('xlsx')} className="btn-secondary text-xs">
                <Download className="h-3.5 w-3.5" /> Export Excel (.xlsx)
              </button>
              <button type="button" onClick={() => downloadReport('pdf')} className="btn-primary text-xs">
                <Download className="h-3.5 w-3.5" /> Export Summary PDF
              </button>
            </div>
          </div>

          <div className="card p-6 space-y-4">
            <h2 className="font-bold text-slate-900 dark:text-white">Scoped ERP / SIS Integration API Keys</h2>
            <form
              className="flex gap-2"
              onSubmit={async (e) => {
                e.preventDefault();
                const res = await apiRequest('/integrations/api-keys', {
                  method: 'POST',
                  body: JSON.stringify({ institution_id: instId, label: newKeyLabel }),
                });
                setRawCreatedKey(res.api_key);
                qc.invalidateQueries({ queryKey: ['inst-apikeys', instId] });
              }}
            >
              <input required className="input" value={newKeyLabel} onChange={(e) => setNewKeyLabel(e.target.value)} placeholder="Key Label" />
              <button type="submit" className="btn-primary shrink-0 text-xs">Generate API Key</button>
            </form>
            {rawCreatedKey && (
              <div className="rounded-lg border border-amber-300 bg-amber-50 dark:bg-amber-950/30 p-3 text-xs">
                <p className="font-bold">Copy this secret API key now (shown once):</p>
                <code className="font-mono break-all">{rawCreatedKey}</code>
              </div>
            )}
            <div className="divide-y divide-slate-200 dark:divide-slate-800 text-xs">
              {apiKeys.map((k: any) => (
                <div key={k.id} className="py-2 flex items-center justify-between">
                  <div>
                    <p className="font-semibold">{k.label} <span className="font-mono text-slate-400">({k.key_prefix}...)</span></p>
                    <p className="text-slate-500">Scopes: {(k.scopes || []).join(', ')} • Calls: {k.usage_count}</p>
                  </div>
                  <StatusBadge status={k.is_active ? 'active' : 'revoked'} />
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {activeTab === 'settings' && (
        <div className="space-y-6">
          {isInstAdmin && (
            <div className="card p-6 space-y-5">
              <div>
                <h2 className="font-bold text-slate-900 dark:text-white flex items-center gap-2">
                  <Sliders className="h-4 w-4 text-royal-600" /> Delegation &amp; Role Permissions
                </h2>
                <p className="mt-1 text-xs text-slate-500">
                  Customize how your institution delegates course allocation, staff onboarding, and result review across roles.
                </p>
              </div>

              <div>
                <p className="text-xs font-semibold uppercase text-slate-500 mb-2">
                  Who can allocate {struct.course_plural.toLowerCase()} to lecturers / teachers?
                </p>
                <div className="grid sm:grid-cols-2 gap-2 text-sm">
                  {[
                    { role: 'institution_admin', label: 'Institution Admin / Principal' },
                    { role: 'hod', label: 'Head of Department (HOD)' },
                    { role: 'exam_officer', label: 'Exam Officer / Deputy Principal' },
                    { role: 'registrar', label: 'Registrar' },
                  ].map((item) => {
                    const checked = delegationDraft.course_allocation_roles.includes(item.role);
                    return (
                      <label key={item.role} className="flex items-center gap-2 rounded-lg border border-slate-200 dark:border-slate-800 px-3 py-2 cursor-pointer">
                        <input
                          type="checkbox"
                          checked={checked}
                          onChange={(e) => {
                            const next = e.target.checked
                              ? Array.from(new Set([...delegationDraft.course_allocation_roles, item.role]))
                              : delegationDraft.course_allocation_roles.filter((r: string) => r !== item.role);
                            setDelegationDraft({ ...delegationDraft, course_allocation_roles: next });
                          }}
                        />
                        <span>{item.label}</span>
                      </label>
                    );
                  })}
                </div>
              </div>

              <div className="space-y-2 text-sm">
                <p className="text-xs font-semibold uppercase text-slate-500">Delegated Staff Creation &amp; Result Review</p>
                <label className="flex items-center gap-2 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={delegationDraft.registrar_can_create_staff}
                    onChange={(e) => setDelegationDraft({ ...delegationDraft, registrar_can_create_staff: e.target.checked })}
                  />
                  <span>Registrar can create HODs, Exam Officers, and Lecturers</span>
                </label>
                <label className="flex items-center gap-2 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={delegationDraft.hod_can_create_lecturers}
                    onChange={(e) => setDelegationDraft({ ...delegationDraft, hod_can_create_lecturers: e.target.checked })}
                  />
                  <span>Heads of Department (HODs) can create Lecturers / Teachers</span>
                </label>
                <label className="flex items-center gap-2 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={delegationDraft.exam_officer_can_create_lecturers}
                    onChange={(e) => setDelegationDraft({ ...delegationDraft, exam_officer_can_create_lecturers: e.target.checked })}
                  />
                  <span>Exam Officer / Deputy Principal can create Lecturers / Teachers</span>
                </label>
                <label className="flex items-center gap-2 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={delegationDraft.hod_can_review_results}
                    onChange={(e) => setDelegationDraft({ ...delegationDraft, hod_can_review_results: e.target.checked })}
                  />
                  <span>Heads of Department (HODs) can review submitted results</span>
                </label>
              </div>

              <div>
                <button
                  type="button"
                  className="btn-primary text-xs"
                  onClick={async () => {
                    try {
                      await apiRequest(`/institutions/${instId}`, {
                        method: 'PATCH',
                        body: JSON.stringify({ settings_json: { delegation_policy: delegationDraft } }),
                      });
                      qc.invalidateQueries({ queryKey: ['my-institutions'] });
                      notify('Delegation & role permissions updated.');
                    } catch (err: any) {
                      notify(err.message);
                    }
                  }}
                >
                  Save Delegation Policy
                </button>
              </div>
            </div>
          )}
          <AccountSecurityPanel institutionId={instId} />
        </div>
      )}
    </DashboardShell>
  );
}
