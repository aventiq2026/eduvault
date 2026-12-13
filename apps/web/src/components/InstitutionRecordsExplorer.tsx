import React, { useEffect, useMemo, useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import {
  ArrowLeft,
  Award,
  Building2,
  CheckCircle,
  ChevronRight,
  Download,
  FileCheck2,
  FolderTree,
  GraduationCap,
  Layers,
  Search,
  SlidersHorizontal,
  Trophy,
  Users,
} from 'lucide-react';
import { apiRequest, openSignedCredentialPdf } from '../lib/api';
import { StructureConfig } from '../lib/institutionStructure';
import { StatusBadge } from './StatusBadge';

interface Props {
  instId: string;
  instName: string;
  userRole?: string;
  struct: StructureConfig;
  faculties: any[];
  departments: any[];
  programmes: any[];
  sessions: any[];
  externalStudentId?: string | null;
  onClearExternalStudent?: () => void;
  onNotify: (msg: string) => void;
}

export function InstitutionRecordsExplorer({
  instId,
  instName,
  userRole,
  struct,
  faculties,
  departments,
  programmes,
  sessions,
  externalStudentId,
  onClearExternalStudent,
  onNotify,
}: Props) {
  const qc = useQueryClient();
  const [selectedFacultyId, setSelectedFacultyId] = useState<string | null>(null);
  const [selectedDeptId, setSelectedDeptId] = useState<string | null>(null);
  const [selectedProgId, setSelectedProgId] = useState<string>('all');
  const [selectedLevel, setSelectedLevel] = useState<string>('all');
  const [selectedStudentId, setSelectedStudentId] = useState<string | null>(externalStudentId || null);
  const [searchQuery, setSearchQuery] = useState('');

  // Class standings controls (Secondary School / cohort ranking)
  const [showStandings, setShowStandings] = useState(struct.use_class_positions);
  const [standingPeriodId, setStandingPeriodId] = useState('');

  // Direct transcript issuance state inside Student Dossier
  const [transcriptType, setTranscriptType] = useState('official');
  const [transcriptPurpose, setTranscriptPurpose] = useState('Official Institutional Academic Transcript');
  const [issuingTranscript, setIssuingTranscript] = useState(false);

  // Student placement & enrollment status edit state
  const [editingPlacement, setEditingPlacement] = useState(false);
  const [placementForm, setPlacementForm] = useState({
    faculty_id: '',
    department_id: '',
    programme_id: '',
    current_level: '',
    status: 'active',
    status_note: '',
  });

  useEffect(() => {
    if (externalStudentId) {
      setSelectedStudentId(externalStudentId);
    }
  }, [externalStudentId]);

  const { data: hierarchy, isLoading: loadingHierarchy } = useQuery<any>({
    queryKey: ['inst-hierarchy', instId],
    queryFn: () => apiRequest(`/institutions/${instId}/academic/hierarchy`),
    enabled: Boolean(instId),
  });

  const { data: studentDossier, isLoading: loadingDossier } = useQuery<any>({
    queryKey: ['student-academic-record', instId, selectedStudentId],
    queryFn: () => apiRequest(`/institutions/${instId}/students/${selectedStudentId}/academic-record`),
    enabled: Boolean(instId && selectedStudentId),
  });

  const allPeriods = useMemo(
    () =>
      sessions.flatMap((s: any) =>
        (s.periods || []).map((p: any) => ({
          ...p,
          session_id: s.id,
          session_name: s.name,
          label: `${s.name} — ${p.name}`,
        }))
      ),
    [sessions]
  );

  const activePeriod = useMemo(
    () => allPeriods.find((p: any) => p.id === standingPeriodId) || allPeriods[0],
    [allPeriods, standingPeriodId]
  );

  const { data: classStandings = [] } = useQuery<any[]>({
    queryKey: ['class-standings', instId, activePeriod?.session_id, activePeriod?.id, selectedDeptId, selectedLevel],
    queryFn: () => {
      const params = new URLSearchParams({
        session_id: activePeriod.session_id,
        period_id: activePeriod.id,
      });
      if (selectedDeptId && selectedDeptId !== '__unassigned__') params.set('department_id', selectedDeptId);
      if (selectedLevel !== 'all') params.set('level', selectedLevel);
      return apiRequest(`/institutions/${instId}/results/class-standings?${params.toString()}`);
    },
    enabled: Boolean(instId && showStandings && activePeriod?.session_id && activePeriod?.id && selectedDeptId && !selectedStudentId),
  });

  const allStudentsFlat = useMemo(() => {
    if (!hierarchy) return [];
    const list: any[] = [];
    for (const f of hierarchy.faculties || []) {
      for (const d of f.departments || []) {
        list.push(...(d.students || []));
      }
      list.push(...(f.direct_students || []));
    }
    for (const d of hierarchy.unassigned_departments || []) {
      list.push(...(d.students || []));
    }
    list.push(...(hierarchy.unassigned_students || []));
    return list;
  }, [hierarchy]);

  const searchResults = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    if (!q) return [];
    return allStudentsFlat.filter(
      (s) =>
        s.full_name?.toLowerCase().includes(q) ||
        s.student_number?.toLowerCase().includes(q) ||
        s.email?.toLowerCase().includes(q)
    );
  }, [allStudentsFlat, searchQuery]);

  const activeFacultyNode = useMemo(() => {
    if (!hierarchy || !selectedFacultyId) return null;
    if (selectedFacultyId === '__unassigned__') {
      return {
        id: '__unassigned__',
        name: `Unassigned / General ${struct.division_singular}`,
        code: 'GEN',
        departments: hierarchy.unassigned_departments || [],
        direct_students: hierarchy.unassigned_students || [],
      };
    }
    return (hierarchy.faculties || []).find((f: any) => f.id === selectedFacultyId) || null;
  }, [hierarchy, selectedFacultyId, struct.division_singular]);

  const activeDeptNode = useMemo(() => {
    if (!hierarchy || !selectedDeptId) return null;
    if (selectedDeptId === '__direct_faculty__' && activeFacultyNode) {
      return {
        id: '__direct_faculty__',
        name: `Direct ${activeFacultyNode.name} Students`,
        code: activeFacultyNode.code,
        programmes: [],
        levels: Array.from(new Set((activeFacultyNode.direct_students || []).map((s: any) => s.current_level).filter(Boolean))),
        students: activeFacultyNode.direct_students || [],
      };
    }
    if (selectedDeptId === '__unassigned_students__') {
      return {
        id: '__unassigned_students__',
        name: 'Students Pending Division Assignment',
        code: 'UNASSIGNED',
        programmes: [],
        levels: Array.from(new Set((hierarchy.unassigned_students || []).map((s: any) => s.current_level).filter(Boolean))),
        students: hierarchy.unassigned_students || [],
      };
    }
    const allDepts = [
      ...(hierarchy.faculties || []).flatMap((f: any) => f.departments || []),
      ...(hierarchy.unassigned_departments || []),
    ];
    return allDepts.find((d: any) => d.id === selectedDeptId) || null;
  }, [hierarchy, selectedDeptId, activeFacultyNode]);

  const filteredDeptStudents = useMemo(() => {
    if (!activeDeptNode) return [];
    return (activeDeptNode.students || []).filter((s: any) => {
      if (selectedProgId !== 'all' && s.programme_id !== selectedProgId) return false;
      if (selectedLevel !== 'all' && s.current_level !== selectedLevel) return false;
      return true;
    });
  }, [activeDeptNode, selectedProgId, selectedLevel]);

  const openStudentDossier = (stu: any) => {
    if (stu.faculty_id && struct.use_faculties) setSelectedFacultyId(stu.faculty_id);
    if (stu.department_id) setSelectedDeptId(stu.department_id);
    setSelectedStudentId(stu.id);
    setSearchQuery('');
    setEditingPlacement(false);
  };

  const closeStudentDossier = () => {
    setSelectedStudentId(null);
    setEditingPlacement(false);
    if (onClearExternalStudent) onClearExternalStudent();
  };

  const canIssueTranscripts = userRole === 'institution_admin' || userRole === 'registrar';

  const handleIssueDirectTranscript = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedStudentId) return;
    setIssuingTranscript(true);
    try {
      const issued = await apiRequest('/transcripts/issue-direct', {
        method: 'POST',
        body: JSON.stringify({
          student_id: selectedStudentId,
          transcript_type: transcriptType,
          purpose: transcriptPurpose,
        }),
      });
      qc.invalidateQueries({ queryKey: ['student-academic-record', instId, selectedStudentId] });
      qc.invalidateQueries({ queryKey: ['inst-transcripts', instId] });
      qc.invalidateQueries({ queryKey: ['inst-analytics', instId] });
      onNotify(`Transcript ${issued.document_ref} (${issued.verification_code}) generated & digitally signed!`);
    } catch (err: any) {
      onNotify(err.message);
    } finally {
      setIssuingTranscript(false);
    }
  };

  const handleSavePlacement = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedStudentId) return;
    try {
      await apiRequest(`/institutions/${instId}/students/${selectedStudentId}`, {
        method: 'PATCH',
        body: JSON.stringify({
          faculty_id: placementForm.faculty_id || null,
          department_id: placementForm.department_id || null,
          programme_id: placementForm.programme_id || null,
          current_level: placementForm.current_level || undefined,
          status: placementForm.status || undefined,
          status_note: placementForm.status_note || undefined,
        }),
      });
      setEditingPlacement(false);
      qc.invalidateQueries({ queryKey: ['inst-hierarchy', instId] });
      qc.invalidateQueries({ queryKey: ['students', instId] });
      qc.invalidateQueries({ queryKey: ['student-academic-record', instId, selectedStudentId] });
      onNotify('Student administrative placement and enrollment status updated.');
    } catch (err: any) {
      onNotify(err.message);
    }
  };

  if (loadingHierarchy) {
    return <div className="card p-8 text-sm text-slate-500">Loading institutional administrative structure...</div>;
  }

  const effectiveFacultiesMode = struct.use_faculties && (hierarchy?.faculties?.length ?? 0) > 0;

  return (
    <div className="space-y-5">
      {/* Top Administrative Breadcrumb + Quick Student Jump */}
      <div className="card p-4 flex flex-col lg:flex-row lg:items-center lg:justify-between gap-3">
        <div className="flex flex-wrap items-center gap-1.5 text-xs font-semibold">
          <button
            type="button"
            onClick={() => {
              closeStudentDossier();
              setSelectedDeptId(null);
              setSelectedFacultyId(null);
              setSelectedProgId('all');
              setSelectedLevel('all');
            }}
            className="inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-royal-700 dark:text-royal-300 bg-royal-500/10 hover:bg-royal-500/20 transition"
          >
            <FolderTree className="h-3.5 w-3.5" />
            {instName}
          </button>

          {activeFacultyNode && (
            <>
              <ChevronRight className="h-3.5 w-3.5 text-slate-400" />
              <button
                type="button"
                onClick={() => {
                  closeStudentDossier();
                  setSelectedDeptId(null);
                  setSelectedProgId('all');
                  setSelectedLevel('all');
                }}
                className="rounded-lg px-2.5 py-1.5 bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-200 hover:bg-slate-200 dark:hover:bg-slate-700 transition"
              >
                {activeFacultyNode.name}
              </button>
            </>
          )}

          {activeDeptNode && (
            <>
              <ChevronRight className="h-3.5 w-3.5 text-slate-400" />
              <button
                type="button"
                onClick={() => closeStudentDossier()}
                className="rounded-lg px-2.5 py-1.5 bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-200 hover:bg-slate-200 dark:hover:bg-slate-700 transition"
              >
                {activeDeptNode.name}
              </button>
            </>
          )}

          {selectedStudentId && studentDossier?.student && (
            <>
              <ChevronRight className="h-3.5 w-3.5 text-slate-400" />
              <span className="rounded-lg px-2.5 py-1.5 bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 font-bold">
                {studentDossier.student.full_name} ({studentDossier.student.student_number})
              </span>
            </>
          )}
        </div>

        <div className="relative w-full lg:w-80">
          <Search className="h-4 w-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            className="input pl-9 text-xs"
            placeholder={`Find student by name or ${struct.student_id_label}...`}
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
          />
          {searchQuery.trim() && (
            <div className="absolute z-20 mt-1 w-full rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 shadow-xl max-h-64 overflow-y-auto divide-y divide-slate-100 dark:divide-slate-800">
              {searchResults.length === 0 ? (
                <p className="p-3 text-xs text-slate-500">No matching students found.</p>
              ) : (
                searchResults.map((stu: any) => (
                  <button
                    key={stu.id}
                    type="button"
                    onClick={() => openStudentDossier(stu)}
                    className="w-full text-left px-3 py-2.5 hover:bg-slate-50 dark:hover:bg-slate-800/70 transition flex items-center justify-between gap-2"
                  >
                    <div>
                      <p className="text-xs font-bold text-slate-900 dark:text-white">{stu.full_name}</p>
                      <p className="text-[11px] text-slate-500">
                        {stu.student_number} • {stu.department_name || stu.faculty_name || 'Unassigned'} • {struct.level_singular} {stu.current_level}
                      </p>
                    </div>
                    <span className="text-[11px] font-bold text-royal-600 dark:text-royal-400 shrink-0">Open →</span>
                  </button>
                ))
              )}
            </div>
          )}
        </div>
      </div>

      {/* TIER 4: Individual Student Academic Record & Transcript Dossier */}
      {selectedStudentId ? (
        <div className="space-y-6">
          <div className="flex items-center justify-between">
            <button type="button" onClick={closeStudentDossier} className="btn-secondary text-xs">
              <ArrowLeft className="h-3.5 w-3.5" /> Back to {activeDeptNode ? activeDeptNode.name : struct.division_plural}
            </button>
          </div>

          {loadingDossier || !studentDossier ? (
            <div className="card p-8 text-sm text-slate-500">Loading student academic record & transcript dossier...</div>
          ) : (
            <>
              {/* Bio & Administrative Placement Banner */}
              <div className="card p-6 space-y-4">
                <div className="flex flex-wrap items-start justify-between gap-4">
                  <div>
                    <div className="flex items-center gap-2.5 flex-wrap">
                      <h2 className="text-xl font-extrabold text-slate-900 dark:text-white">
                        {studentDossier.student.full_name}
                      </h2>
                      <StatusBadge status={studentDossier.student.status} />
                    </div>
                    <p className="mt-1 text-xs font-mono text-slate-500">
                      {struct.student_id_label}: <b className="text-slate-800 dark:text-slate-200">{studentDossier.student.student_number}</b> •{' '}
                      {studentDossier.student.email} • Admitted {studentDossier.student.admission_year}
                    </p>
                    <div className="mt-3 flex flex-wrap gap-2 text-xs">
                      {struct.use_faculties && (
                        <span className="rounded-md bg-slate-100 dark:bg-slate-800 px-2.5 py-1 font-medium">
                          {struct.division_singular}: <b>{studentDossier.student.faculty || 'Unassigned'}</b>
                        </span>
                      )}
                      {struct.use_departments && (
                        <span className="rounded-md bg-slate-100 dark:bg-slate-800 px-2.5 py-1 font-medium">
                          {struct.subdivision_singular}: <b>{studentDossier.student.department || 'Unassigned'}</b>
                        </span>
                      )}
                      {struct.use_programmes && (
                        <span className="rounded-md bg-slate-100 dark:bg-slate-800 px-2.5 py-1 font-medium">
                          {struct.programme_singular}: <b>{studentDossier.student.programme || 'Unassigned'}</b>
                        </span>
                      )}
                      <span className="rounded-md bg-royal-500/10 text-royal-700 dark:text-royal-300 px-2.5 py-1 font-bold">
                        {struct.level_singular}: {studentDossier.student.current_level}
                      </span>
                    </div>
                  </div>

                  {canIssueTranscripts && (
                    <button
                      type="button"
                      onClick={() => {
                        const rawStu = allStudentsFlat.find((x: any) => x.id === selectedStudentId);
                        setPlacementForm({
                          faculty_id: rawStu?.faculty_id || '',
                          department_id: rawStu?.department_id || '',
                          programme_id: rawStu?.programme_id || '',
                          current_level: studentDossier.student.current_level || '',
                          status: studentDossier.student.status || 'active',
                          status_note: '',
                        });
                        setEditingPlacement((v) => !v);
                      }}
                      className="btn-secondary text-xs"
                    >
                      <SlidersHorizontal className="h-3.5 w-3.5" /> Placement & Enrollment Status
                    </button>
                  )}
                </div>

                {editingPlacement && (
                  <form onSubmit={handleSavePlacement} className="pt-3 border-t border-slate-200 dark:border-slate-800 grid sm:grid-cols-5 gap-3">
                    {struct.use_faculties && (
                      <select
                        className="input text-xs"
                        value={placementForm.faculty_id}
                        onChange={(e) => setPlacementForm({ ...placementForm, faculty_id: e.target.value, department_id: '', programme_id: '' })}
                      >
                        <option value="">Select {struct.division_singular}</option>
                        {faculties.map((f: any) => (
                          <option key={f.id} value={f.id}>{f.name} ({f.code})</option>
                        ))}
                      </select>
                    )}
                    {struct.use_departments && (
                      <select
                        className="input text-xs"
                        value={placementForm.department_id}
                        onChange={(e) => setPlacementForm({ ...placementForm, department_id: e.target.value, programme_id: '' })}
                      >
                        <option value="">Select {struct.subdivision_singular}</option>
                        {departments
                          .filter((d: any) => !placementForm.faculty_id || d.faculty_id === placementForm.faculty_id)
                          .map((d: any) => (
                            <option key={d.id} value={d.id}>{d.name} ({d.code})</option>
                          ))}
                      </select>
                    )}
                    {struct.use_programmes && (
                      <select
                        className="input text-xs"
                        value={placementForm.programme_id}
                        onChange={(e) => setPlacementForm({ ...placementForm, programme_id: e.target.value })}
                      >
                        <option value="">Select {struct.programme_singular}</option>
                        {programmes
                          .filter((p: any) => !placementForm.department_id || p.department_id === placementForm.department_id)
                          .map((p: any) => (
                            <option key={p.id} value={p.id}>{p.name} ({p.code})</option>
                          ))}
                      </select>
                    )}
                    <input
                      className="input text-xs"
                      placeholder={struct.level_singular}
                      value={placementForm.current_level}
                      onChange={(e) => setPlacementForm({ ...placementForm, current_level: e.target.value })}
                    />
                    <select
                      className="input text-xs"
                      value={placementForm.status}
                      onChange={(e) => setPlacementForm({ ...placementForm, status: e.target.value })}
                    >
                      <option value="active">Status: Active</option>
                      <option value="graduated">Status: Graduated</option>
                      <option value="transferred">Status: Transferred (Good Standing)</option>
                      <option value="withdrawn">Status: Withdrawn (Discontinued)</option>
                      <option value="suspended">Status: Suspended</option>
                    </select>
                    {(placementForm.status === 'transferred' || placementForm.status === 'withdrawn' || placementForm.status === 'suspended') && (
                      <input
                        className="input text-xs sm:col-span-4"
                        placeholder={
                          placementForm.status === 'transferred'
                            ? 'Receiving institution / transfer reference note...'
                            : 'Official registry status reason / note...'
                        }
                        value={placementForm.status_note}
                        onChange={(e) => setPlacementForm({ ...placementForm, status_note: e.target.value })}
                      />
                    )}
                    <button type="submit" className="btn-primary text-xs">Save Record</button>
                  </form>
                )}
              </div>

              {/* KPI Summary Cards */}
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
                <div className="card p-5">
                  <p className="text-xs font-semibold uppercase text-slate-500">Cumulative GPA</p>
                  <p className="mt-1.5 text-3xl font-extrabold text-royal-600 dark:text-royal-400">
                    {Number(studentDossier.summary?.cgpa || 0).toFixed(2)}
                  </p>
                </div>
                <div className="card p-5">
                  <p className="text-xs font-semibold uppercase text-slate-500">
                    {struct.use_credit_units ? 'Earned Credit Units' : `Published ${struct.course_plural}`}
                  </p>
                  <p className="mt-1.5 text-3xl font-extrabold text-slate-900 dark:text-white">
                    {struct.use_credit_units
                      ? studentDossier.summary?.total_credit_units ?? 0
                      : studentDossier.summary?.courses_counted ?? 0}
                  </p>
                </div>
                <div className="card p-5">
                  <p className="text-xs font-semibold uppercase text-slate-500">Academic Standing</p>
                  <p className="mt-2 text-base font-extrabold text-emerald-600 dark:text-emerald-400">
                    {studentDossier.summary?.standing || '—'}
                  </p>
                </div>
                <div className="card p-5">
                  <p className="text-xs font-semibold uppercase text-slate-500">Completion / Graduation</p>
                  <p className="mt-2 text-sm font-bold text-slate-900 dark:text-white">
                    {studentDossier.graduation_eligibility?.eligible ? (
                      <span className="text-emerald-600">Eligible for Graduation</span>
                    ) : (
                      <span>
                        {studentDossier.graduation_eligibility?.earned_credits ?? 0} /{' '}
                        {studentDossier.graduation_eligibility?.required_credits ?? 120} Credits
                      </span>
                    )}
                  </p>
                </div>
              </div>

              {/* Official Transcript Issuance & Signed Credentials Panel */}
              {canIssueTranscripts && (
                <div className="card p-6 space-y-4 border-royal-500/25">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <h3 className="font-bold text-slate-900 dark:text-white flex items-center gap-2">
                        <FileCheck2 className="h-4 w-4 text-royal-600" /> Official Transcript & Cryptographic Credentials
                      </h3>
                      <p className="text-xs text-slate-500">
                        Generate an Ed25519-signed PDF transcript with QR verification directly from this student&apos;s published academic record.
                      </p>
                    </div>
                  </div>

                  <form onSubmit={handleIssueDirectTranscript} className="grid sm:grid-cols-4 gap-3">
                    <select className="input text-xs" value={transcriptType} onChange={(e) => setTranscriptType(e.target.value)}>
                      <option value="official">Official Transcript</option>
                      <option value="transfer">Official Transfer Transcript</option>
                      <option value="unofficial">Unofficial Statement</option>
                      <option value="interim">Interim Transcript</option>
                      <option value="final">Final Graduation Transcript</option>
                      <option value="consolidated">Consolidated Academic Record</option>
                    </select>
                    <input
                      required
                      className="input text-xs sm:col-span-2"
                      value={transcriptPurpose}
                      onChange={(e) => setTranscriptPurpose(e.target.value)}
                      placeholder="Purpose / Recipient"
                    />
                    <button type="submit" disabled={issuingTranscript} className="btn-primary text-xs">
                      <CheckCircle className="h-3.5 w-3.5" />
                      {issuingTranscript ? 'Signing PDF...' : 'Generate & Sign PDF'}
                    </button>
                  </form>

                  {(studentDossier.credentials || []).length > 0 && (
                    <div className="overflow-x-auto pt-2">
                      <table className="w-full text-left text-xs">
                        <thead className="uppercase text-slate-500 border-b border-slate-200 dark:border-slate-800">
                          <tr>
                            <th className="py-2">Document Ref</th>
                            <th className="py-2">Verification Code</th>
                            <th className="py-2">Issued At</th>
                            <th className="py-2">Status</th>
                            <th className="py-2">Signed PDF</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                          {studentDossier.credentials.map((cr: any) => (
                            <tr key={cr.id}>
                              <td className="py-2 font-mono font-semibold">{cr.document_ref}</td>
                              <td className="py-2 font-mono text-royal-600 dark:text-royal-400">{cr.verification_code}</td>
                              <td className="py-2 text-slate-500">{cr.issued_at ? new Date(cr.issued_at).toLocaleString() : '—'}</td>
                              <td className="py-2"><StatusBadge status={cr.status} /></td>
                              <td className="py-2">
                                <button
                                  type="button"
                                  onClick={() => openSignedCredentialPdf(cr.id)}
                                  className="btn-secondary text-xs py-1 px-2.5"
                                >
                                  <Download className="h-3.5 w-3.5" /> View / Download PDF
                                </button>
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </div>
              )}

              {/* Published Academic Transcript Breakdown by Session & Semester/Term */}
              <div className="space-y-4">
                <h3 className="text-sm font-bold uppercase tracking-wider text-slate-500">
                  Published Academic Record (By Session & {struct.period_type === 'term' ? 'Term' : 'Semester'})
                </h3>
                {(studentDossier.periods || []).length === 0 ? (
                  <div className="card p-6 text-sm text-slate-500">
                    No published results yet for this student. Check pending pipeline results below or enter scores in Results Workflow.
                  </div>
                ) : (
                  (studentDossier.periods || []).map((p: any) => (
                    <div key={`${p.session_id}-${p.period_id}`} className="card p-6">
                      <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
                        <h4 className="font-bold text-slate-900 dark:text-white">
                          {p.session_name} — {p.period_name}
                        </h4>
                        <div className="flex items-center gap-2">
                          {struct.use_credit_units && (
                            <span className="rounded-lg bg-slate-100 dark:bg-slate-800 px-2.5 py-1 text-xs font-semibold">
                              Units: {p.total_credit_units}
                            </span>
                          )}
                          <span className="rounded-lg bg-royal-600/10 px-3 py-1 text-xs font-bold text-royal-700 dark:text-royal-300">
                            {struct.period_type === 'term' ? 'Term GPA' : 'Semester GPA'}: {Number(p.gpa || 0).toFixed(2)}
                          </span>
                        </div>
                      </div>
                      <div className="overflow-x-auto">
                        <table className="w-full text-left text-sm">
                          <thead className="text-xs uppercase text-slate-500 border-b border-slate-200 dark:border-slate-800">
                            <tr>
                              <th className="py-2">Code</th>
                              <th className="py-2">{struct.course_singular} Title</th>
                              {struct.use_credit_units && <th className="py-2">Units</th>}
                              <th className="py-2">CA / Exam</th>
                              <th className="py-2">Total</th>
                              <th className="py-2">Grade</th>
                              <th className="py-2">GP</th>
                              <th className="py-2">Remark</th>
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                            {p.courses.map((c: any) => (
                              <tr key={c.result_id}>
                                <td className="py-2 font-mono font-semibold">{c.course_code}</td>
                                <td className="py-2">{c.course_title}</td>
                                {struct.use_credit_units && <td className="py-2">{c.credit_units}</td>}
                                <td className="py-2">{c.ca_score} / {c.exam_score}</td>
                                <td className="py-2 font-bold">{c.total_score}</td>
                                <td className="py-2 font-bold text-royal-600 dark:text-royal-400">{c.grade}</td>
                                <td className="py-2">{c.grade_point}</td>
                                <td className="py-2 text-xs text-slate-500">{c.remark || '—'}</td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    </div>
                  ))
                )}
              </div>

              {/* Unpublished / In-Pipeline Results for this Student */}
              {(studentDossier.all_results || []).some((r: any) => r.status !== 'published') && (
                <div className="card p-6 space-y-3">
                  <h3 className="font-bold text-slate-900 dark:text-white text-sm">
                    Unpublished / In-Pipeline Entries
                  </h3>
                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-xs">
                      <thead className="uppercase text-slate-500 border-b border-slate-200 dark:border-slate-800">
                        <tr>
                          <th className="py-2">Session / Period</th>
                          <th className="py-2">{struct.course_singular}</th>
                          <th className="py-2">CA / Exam</th>
                          <th className="py-2">Total (Grade)</th>
                          <th className="py-2">Workflow Stage</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                        {studentDossier.all_results
                          .filter((r: any) => r.status !== 'published')
                          .map((r: any) => (
                            <tr key={r.id}>
                              <td className="py-2">{r.session_name} — {r.period_name}</td>
                              <td className="py-2 font-mono">{r.course_code} — {r.course_title}</td>
                              <td className="py-2">{r.ca_score} / {r.exam_score}</td>
                              <td className="py-2 font-bold">{r.total_score} ({r.grade})</td>
                              <td className="py-2"><StatusBadge status={r.status} /></td>
                            </tr>
                          ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}
            </>
          )}
        </div>
      ) : selectedDeptId && activeDeptNode ? (
        /* TIER 3: Inside a Department / Stream -> Programmes, Levels/Classes, Standings & Student Roster */
        <div className="space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-3">
              <button
                type="button"
                onClick={() => {
                  setSelectedDeptId(null);
                  setSelectedProgId('all');
                  setSelectedLevel('all');
                }}
                className="btn-secondary text-xs"
              >
                <ArrowLeft className="h-3.5 w-3.5" /> Back
              </button>
              <div>
                <h2 className="text-lg font-extrabold text-slate-900 dark:text-white">
                  {activeDeptNode.name}{' '}
                  <span className="text-xs font-mono text-slate-400">({activeDeptNode.code})</span>
                </h2>
                <p className="text-xs text-slate-500">
                  Select a {struct.programme_singular.toLowerCase()} or {struct.level_singular.toLowerCase()} below, then click any student to inspect their full academic record & transcript.
                </p>
              </div>
            </div>

            <button
              type="button"
              onClick={() => setShowStandings((s) => !s)}
              className="btn-secondary text-xs"
            >
              <Trophy className="h-3.5 w-3.5 text-amber-500" />
              {showStandings ? 'Hide Ranked Standings' : `Ranked ${struct.level_singular} Standings`}
            </button>
          </div>

          {/* Programme & Level Filter Bar */}
          <div className="card p-4 space-y-3">
            {struct.use_programmes && (activeDeptNode.programmes || []).length > 0 && (
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-xs font-bold uppercase text-slate-500 mr-1">{struct.programme_plural}:</span>
                <button
                  type="button"
                  onClick={() => setSelectedProgId('all')}
                  className={`rounded-lg px-3 py-1 text-xs font-semibold transition ${
                    selectedProgId === 'all'
                      ? 'bg-royal-600 text-white'
                      : 'bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300'
                  }`}
                >
                  All ({activeDeptNode.students?.length || 0})
                </button>
                {activeDeptNode.programmes.map((p: any) => (
                  <button
                    key={p.id}
                    type="button"
                    onClick={() => setSelectedProgId(p.id)}
                    className={`rounded-lg px-3 py-1 text-xs font-semibold transition ${
                      selectedProgId === p.id
                        ? 'bg-royal-600 text-white'
                        : 'bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300'
                    }`}
                  >
                    {p.code} — {p.name} ({p.students_count})
                  </button>
                ))}
              </div>
            )}

            {(activeDeptNode.levels || []).length > 0 && (
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-xs font-bold uppercase text-slate-500 mr-1">{struct.level_plural}:</span>
                <button
                  type="button"
                  onClick={() => setSelectedLevel('all')}
                  className={`rounded-lg px-2.5 py-1 text-xs font-semibold transition ${
                    selectedLevel === 'all'
                      ? 'bg-emerald-600 text-white'
                      : 'bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300'
                  }`}
                >
                  All {struct.level_plural}
                </button>
                {activeDeptNode.levels.map((lvl: string) => (
                  <button
                    key={lvl}
                    type="button"
                    onClick={() => setSelectedLevel(lvl)}
                    className={`rounded-lg px-2.5 py-1 text-xs font-semibold transition ${
                      selectedLevel === lvl
                        ? 'bg-emerald-600 text-white'
                        : 'bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300'
                    }`}
                  >
                    {struct.level_singular} {lvl}
                  </button>
                ))}
              </div>
            )}
          </div>

          {/* Optional Class Standings / Cohort Rankings */}
          {showStandings && allPeriods.length > 0 && (
            <div className="card p-5 space-y-3 border-amber-500/30">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="text-sm font-bold text-slate-900 dark:text-white flex items-center gap-2">
                  <Award className="h-4 w-4 text-amber-500" /> Ranked {struct.level_singular} Standings
                </h3>
                <select
                  className="input w-auto text-xs"
                  value={activePeriod?.id || ''}
                  onChange={(e) => setStandingPeriodId(e.target.value)}
                >
                  {allPeriods.map((p: any) => (
                    <option key={p.id} value={p.id}>{p.label}</option>
                  ))}
                </select>
              </div>
              {classStandings.length === 0 ? (
                <p className="text-xs text-slate-500">No published scores found for this period/selection.</p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead className="uppercase text-slate-500 border-b border-slate-200 dark:border-slate-800">
                      <tr>
                        <th className="py-2">Position</th>
                        <th className="py-2">{struct.student_id_label}</th>
                        <th className="py-2">Student Name</th>
                        <th className="py-2">{struct.course_plural} Taken</th>
                        <th className="py-2">Total Marks</th>
                        <th className="py-2">Average Score</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                      {classStandings.map((row: any) => (
                        <tr key={row.student_id}>
                          <td className="py-2 font-extrabold text-amber-600">#{row.position}</td>
                          <td className="py-2 font-mono">{row.student_number}</td>
                          <td className="py-2 font-semibold">{row.full_name}</td>
                          <td className="py-2">{row.subjects_taken}</td>
                          <td className="py-2">{row.total_marks}</td>
                          <td className="py-2 font-bold">{row.average_score}%</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          )}

          {/* Student Records Table inside Department / Programme / Level */}
          <div className="card p-6 overflow-x-auto">
            <h3 className="font-bold text-slate-900 dark:text-white mb-4 flex items-center gap-2">
              <GraduationCap className="h-4 w-4 text-royal-600" />
              Student Academic Records ({filteredDeptStudents.length})
            </h3>
            {filteredDeptStudents.length === 0 ? (
              <p className="text-sm text-slate-500">No students registered under this selection yet.</p>
            ) : (
              <table className="w-full text-left text-sm">
                <thead className="text-xs uppercase text-slate-500 border-b border-slate-200 dark:border-slate-800">
                  <tr>
                    <th className="py-2">{struct.student_id_label}</th>
                    <th className="py-2">Student Name</th>
                    {struct.use_programmes && <th className="py-2">{struct.programme_singular}</th>}
                    <th className="py-2">{struct.level_singular}</th>
                    <th className="py-2">{struct.use_credit_units ? 'CGPA' : 'Avg Score'}</th>
                    <th className="py-2">Results</th>
                    <th className="py-2">Standing</th>
                    <th className="py-2 text-right">Record & Transcript</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                  {filteredDeptStudents.map((stu: any) => (
                    <tr key={stu.id} className="hover:bg-slate-50/80 dark:hover:bg-slate-800/40 transition">
                      <td className="py-2.5 font-mono font-semibold text-xs">{stu.student_number}</td>
                      <td className="py-2.5 font-semibold text-slate-900 dark:text-white">{stu.full_name}</td>
                      {struct.use_programmes && (
                        <td className="py-2.5 text-xs text-slate-500">{stu.programme_code || stu.programme_name || '—'}</td>
                      )}
                      <td className="py-2.5 text-xs font-semibold">{stu.current_level}</td>
                      <td className="py-2.5 font-bold text-royal-600 dark:text-royal-400">
                        {struct.use_credit_units ? Number(stu.cgpa || 0).toFixed(2) : `${stu.average_score}%`}
                      </td>
                      <td className="py-2.5 text-xs">
                        <span className="font-semibold text-emerald-600">{stu.published_results_count} pub</span>
                        {stu.pending_results_count > 0 && (
                          <span className="ml-1.5 text-amber-600">• {stu.pending_results_count} pending</span>
                        )}
                      </td>
                      <td className="py-2.5 text-xs text-slate-600 dark:text-slate-300">{stu.standing}</td>
                      <td className="py-2.5 text-right">
                        <button
                          type="button"
                          onClick={() => openStudentDossier(stu)}
                          className="btn-primary text-xs py-1.5 px-3"
                        >
                          Open Record →
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        </div>
      ) : effectiveFacultiesMode && !selectedFacultyId ? (
        /* TIER 1: Top-Level Faculties / Schools / Sections */
        <div className="space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="text-lg font-extrabold text-slate-900 dark:text-white">
                Browse Records by {struct.division_singular}
              </h2>
              <p className="text-xs text-slate-500">
                {struct.division_plural} → {struct.subdivision_plural}
                {struct.use_programmes ? ` → ${struct.programme_plural}` : ''} → {struct.level_plural} → Individual Student Records
              </p>
            </div>
          </div>

          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
            {(hierarchy?.faculties || []).map((fac: any) => (
              <button
                key={fac.id}
                type="button"
                onClick={() => setSelectedFacultyId(fac.id)}
                className="card p-5 text-left hover:border-royal-500/60 hover:shadow-md transition group flex flex-col justify-between"
              >
                <div>
                  <div className="flex items-center justify-between gap-2">
                    <span className="inline-flex items-center gap-1.5 rounded-lg bg-royal-500/10 px-2.5 py-1 text-xs font-mono font-bold text-royal-700 dark:text-royal-300">
                      <Building2 className="h-3.5 w-3.5" /> {fac.code}
                    </span>
                    <ChevronRight className="h-4 w-4 text-slate-400 group-hover:text-royal-600 group-hover:translate-x-0.5 transition" />
                  </div>
                  <h3 className="mt-3 text-base font-extrabold text-slate-900 dark:text-white">{fac.name}</h3>
                </div>

                <div className="mt-5 pt-3 border-t border-slate-100 dark:border-slate-800 grid grid-cols-3 gap-2 text-xs">
                  <div>
                    <p className="text-slate-400">{struct.subdivision_plural}</p>
                    <p className="font-extrabold text-slate-900 dark:text-white">{fac.stats.departments_count}</p>
                  </div>
                  <div>
                    <p className="text-slate-400">Students</p>
                    <p className="font-extrabold text-slate-900 dark:text-white">{fac.stats.students_count}</p>
                  </div>
                  <div>
                    <p className="text-slate-400">Results</p>
                    <p className="font-extrabold text-emerald-600">{fac.stats.published_results_count}</p>
                  </div>
                </div>
              </button>
            ))}

            {((hierarchy?.unassigned_departments?.length || 0) > 0 || (hierarchy?.unassigned_students?.length || 0) > 0) && (
              <button
                type="button"
                onClick={() => {
                  if ((hierarchy?.unassigned_departments?.length || 0) > 0) {
                    setSelectedFacultyId('__unassigned__');
                  } else {
                    setSelectedDeptId('__unassigned_students__');
                  }
                }}
                className="card p-5 text-left border-dashed hover:border-amber-500/60 transition flex flex-col justify-between"
              >
                <div>
                  <span className="inline-flex items-center gap-1.5 rounded-lg bg-amber-500/10 px-2.5 py-1 text-xs font-bold text-amber-700 dark:text-amber-300">
                    Unassigned Records
                  </span>
                  <h3 className="mt-3 text-base font-bold text-slate-900 dark:text-white">
                    General / Unassigned {struct.subdivision_plural} & Students
                  </h3>
                </div>
                <p className="mt-4 text-xs text-slate-500">
                  {hierarchy?.unassigned_departments?.length || 0} {struct.subdivision_plural.toLowerCase()} •{' '}
                  {hierarchy?.unassigned_students?.length || 0} unassigned students
                </p>
              </button>
            )}
          </div>
        </div>
      ) : (
        /* TIER 2: Departments / Streams inside selected Faculty (or Root if faculties aren't used) */
        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-3">
              {effectiveFacultiesMode && (
                <button type="button" onClick={() => setSelectedFacultyId(null)} className="btn-secondary text-xs">
                  <ArrowLeft className="h-3.5 w-3.5" /> All {struct.division_plural}
                </button>
              )}
              <div>
                <h2 className="text-lg font-extrabold text-slate-900 dark:text-white">
                  {activeFacultyNode ? `${activeFacultyNode.name} — ${struct.subdivision_plural}` : `Browse by ${struct.subdivision_singular}`}
                </h2>
                <p className="text-xs text-slate-500">
                  Select a {struct.subdivision_singular.toLowerCase()} to inspect its {struct.level_plural.toLowerCase()}, student records, and official transcripts.
                </p>
              </div>
            </div>
          </div>

          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
            {(activeFacultyNode ? activeFacultyNode.departments : [
              ...(hierarchy?.faculties || []).flatMap((f: any) => f.departments || []),
              ...(hierarchy?.unassigned_departments || []),
            ]).map((dept: any) => (
              <button
                key={dept.id}
                type="button"
                onClick={() => {
                  setSelectedDeptId(dept.id);
                  setSelectedProgId('all');
                  setSelectedLevel('all');
                }}
                className="card p-5 text-left hover:border-royal-500/60 hover:shadow-md transition group flex flex-col justify-between"
              >
                <div>
                  <div className="flex items-center justify-between">
                    <span className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-500/10 px-2.5 py-1 text-xs font-mono font-bold text-emerald-700 dark:text-emerald-300">
                      <Layers className="h-3.5 w-3.5" /> {dept.code}
                    </span>
                    <ChevronRight className="h-4 w-4 text-slate-400 group-hover:text-royal-600 transition" />
                  </div>
                  <h3 className="mt-3 text-base font-extrabold text-slate-900 dark:text-white">{dept.name}</h3>
                  {struct.use_programmes && (dept.programmes || []).length > 0 && (
                    <p className="mt-1 text-xs text-slate-500 truncate">
                      {dept.programmes.map((p: any) => p.name).join(', ')}
                    </p>
                  )}
                </div>

                <div className="mt-5 pt-3 border-t border-slate-100 dark:border-slate-800 grid grid-cols-3 gap-2 text-xs">
                  <div>
                    <p className="text-slate-400">{struct.course_plural}</p>
                    <p className="font-extrabold text-slate-900 dark:text-white">{dept.stats.courses_count}</p>
                  </div>
                  <div>
                    <p className="text-slate-400">Students</p>
                    <p className="font-extrabold text-slate-900 dark:text-white">{dept.stats.students_count}</p>
                  </div>
                  <div>
                    <p className="text-slate-400">Published</p>
                    <p className="font-extrabold text-emerald-600">{dept.stats.published_results_count}</p>
                  </div>
                </div>
              </button>
            ))}

            {activeFacultyNode && (activeFacultyNode.direct_students || []).length > 0 && (
              <button
                type="button"
                onClick={() => setSelectedDeptId('__direct_faculty__')}
                className="card p-5 text-left border-dashed hover:border-royal-500/60 transition flex flex-col justify-between"
              >
                <div>
                  <span className="inline-flex items-center gap-1.5 rounded-lg bg-slate-200 dark:bg-slate-800 px-2.5 py-1 text-xs font-bold">
                    <Users className="h-3.5 w-3.5" /> Direct Roster
                  </span>
                  <h3 className="mt-3 text-base font-bold text-slate-900 dark:text-white">
                    Students Assigned Directly to {activeFacultyNode.code}
                  </h3>
                </div>
                <p className="mt-4 text-xs font-semibold text-royal-600">
                  {activeFacultyNode.direct_students.length} students →
                </p>
              </button>
            )}

            {!effectiveFacultiesMode && (hierarchy?.unassigned_students || []).length > 0 && (
              <button
                type="button"
                onClick={() => setSelectedDeptId('__unassigned_students__')}
                className="card p-5 text-left border-dashed hover:border-amber-500/60 transition flex flex-col justify-between"
              >
                <div>
                  <span className="rounded-lg bg-amber-500/10 px-2.5 py-1 text-xs font-bold text-amber-700 dark:text-amber-300">
                    Unassigned
                  </span>
                  <h3 className="mt-3 text-base font-bold text-slate-900 dark:text-white">
                    Students Pending {struct.subdivision_singular} Assignment
                  </h3>
                </div>
                <p className="mt-4 text-xs text-slate-500">{hierarchy.unassigned_students.length} students →</p>
              </button>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
