import { useQuery } from '@tanstack/react-query';
import { Download, ShieldCheck } from 'lucide-react';
import { useParams } from 'react-router-dom';
import { Navbar } from '../components/Navbar';
import { StatusBadge } from '../components/StatusBadge';
import { apiRequest, getCredentialPdfUrl } from '../lib/api';

export function SharedCredentialPage() {
  const { token } = useParams();
  const { data, isLoading, error } = useQuery<any>({
    queryKey: ['shared-cred', token],
    queryFn: () => apiRequest(`/public/share/${token}`),
    enabled: Boolean(token),
    retry: false,
  });

  return (
    <div className="min-h-screen flex flex-col">
      <Navbar />
      <main className="mx-auto max-w-4xl w-full px-4 py-10">
        {isLoading && <div className="card p-8 text-center text-sm text-slate-500">Loading shared academic record...</div>}
        {error && (
          <div className="card p-8 text-center text-rose-600 dark:text-rose-400">
            {(error as Error).message}
          </div>
        )}
        {data && (
          <div className="card p-6 sm:p-8 space-y-6">
            <div className="flex flex-wrap items-start justify-between gap-4 border-b border-slate-200 dark:border-slate-800 pb-5">
              <div>
                <div className="flex items-center gap-2 text-royal-600 dark:text-royal-400 text-xs font-bold uppercase tracking-wider">
                  <ShieldCheck className="h-4 w-4" /> Authorized Shared Transcript
                </div>
                <h1 className="mt-1 text-2xl font-extrabold text-slate-900 dark:text-white">
                  {data.payload?.institution?.name}
                </h1>
                <p className="text-sm text-slate-500">
                  {data.payload?.student?.full_name} • {data.payload?.student?.student_number} • Ref: {data.document_ref}
                </p>
              </div>
              <div className="flex items-center gap-3">
                <StatusBadge status={data.status} />
                {data.allow_download && (
                  <a
                    href={getCredentialPdfUrl(data.credential_id, token)}
                    target="_blank"
                    rel="noreferrer"
                    className="btn-primary"
                  >
                    <Download className="h-4 w-4" /> Download Signed PDF
                  </a>
                )}
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
              <div className="rounded-lg bg-slate-50 dark:bg-slate-800/60 p-4">
                <p className="text-xs text-slate-500">Cumulative GPA (CGPA)</p>
                <p className="text-2xl font-extrabold text-royal-600 dark:text-royal-400">
                  {data.payload?.summary?.cgpa?.toFixed?.(2) ?? '0.00'}
                </p>
              </div>
              <div className="rounded-lg bg-slate-50 dark:bg-slate-800/60 p-4">
                <p className="text-xs text-slate-500">Total Credits</p>
                <p className="text-2xl font-extrabold text-slate-900 dark:text-white">
                  {data.payload?.summary?.total_credit_units ?? 0}
                </p>
              </div>
              <div className="rounded-lg bg-slate-50 dark:bg-slate-800/60 p-4">
                <p className="text-xs text-slate-500">Academic Standing</p>
                <p className="text-base font-bold text-slate-900 dark:text-white mt-1">
                  {data.payload?.summary?.standing}
                </p>
              </div>
            </div>

            {(data.payload?.periods || []).map((p: any) => (
              <div key={`${p.session_id}-${p.period_id}`} className="space-y-2">
                <h2 className="text-sm font-bold text-slate-900 dark:text-white">
                  {p.session_name} — {p.period_name} (GPA: {p.gpa?.toFixed?.(2)})
                </h2>
                <div className="overflow-x-auto rounded-lg border border-slate-200 dark:border-slate-800">
                  <table className="w-full text-left text-sm">
                    <thead className="bg-slate-50 dark:bg-slate-800 text-xs uppercase text-slate-500">
                      <tr>
                        <th className="px-3 py-2">Code</th>
                        <th className="px-3 py-2">Course Title</th>
                        <th className="px-3 py-2">Units</th>
                        <th className="px-3 py-2">Score</th>
                        <th className="px-3 py-2">Grade</th>
                        <th className="px-3 py-2">Points</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                      {p.courses.map((c: any) => (
                        <tr key={c.course_code}>
                          <td className="px-3 py-2 font-mono font-semibold">{c.course_code}</td>
                          <td className="px-3 py-2">{c.course_title}</td>
                          <td className="px-3 py-2">{c.credit_units}</td>
                          <td className="px-3 py-2">{c.total_score}</td>
                          <td className="px-3 py-2 font-bold">{c.grade}</td>
                          <td className="px-3 py-2">{c.grade_point}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            ))}
          </div>
        )}
      </main>
    </div>
  );
}
