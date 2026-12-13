export function StatusBadge({ status }: { status: string }) {
  const s = (status || '').toLowerCase();
  let cls = 'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300 border border-slate-200 dark:border-slate-700';
  if (['approved', 'published', 'valid', 'verified', 'succeeded', 'active', 'graduated', 'authentic_and_valid', 'generated'].includes(s)) {
    cls = 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-800';
  } else if (s === 'transferred') {
    cls = 'bg-sky-100 text-sky-800 dark:bg-sky-950/60 dark:text-sky-300 border border-sky-200 dark:border-sky-800';
  } else if (s === 'withdrawn') {
    cls = 'bg-slate-200 text-slate-700 dark:bg-slate-800 dark:text-slate-300 border border-slate-300 dark:border-slate-700';
  } else if (['pending', 'submitted', 'in_review', 'pending_student', 'exam_officer_approved', 'registrar_approved', 'draft'].includes(s)) {
    cls = 'bg-amber-100 text-amber-800 dark:bg-amber-950/60 dark:text-amber-300 border border-amber-200 dark:border-amber-800';
  } else if (['rejected', 'revoked', 'suspended', 'denied', 'failed', 'document_altered', 'invalid_signature', 'authentic_but_revoked'].includes(s)) {
    cls = 'bg-rose-100 text-rose-800 dark:bg-rose-950/60 dark:text-rose-300 border border-rose-200 dark:border-rose-800';
  }

  return (
    <span className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-semibold capitalize ${cls}`}>
      {status.replace(/_/g, ' ')}
    </span>
  );
}
