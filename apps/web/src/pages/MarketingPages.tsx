import React, { useState } from 'react';
import {
  Building2,
  CheckCircle2,
  FileCheck2,
  GraduationCap,
  HelpCircle,
  Lock,
  Mail,
  ShieldCheck,
  Users,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import { Navbar } from '../components/Navbar';

function PageContainer({ title, subtitle, children }: { title: string; subtitle: string; children: React.ReactNode }) {
  return (
    <div className="min-h-screen flex flex-col">
      <Navbar />
      <section className="bg-slate-900 text-white py-14">
        <div className="mx-auto max-w-5xl px-4 sm:px-6">
          <h1 className="text-3xl sm:text-4xl font-extrabold tracking-tight">{title}</h1>
          <p className="mt-3 text-slate-300 max-w-3xl">{subtitle}</p>
        </div>
      </section>
      <main className="mx-auto max-w-5xl w-full px-4 py-12 sm:px-6 flex-1 space-y-8">{children}</main>
    </div>
  );
}

export function AboutPage() {
  return (
    <PageContainer
      title="About EDUVAULT"
      subtitle="Eliminating academic credential delays, loss, and document fraud for institutions, learners, and verifiers worldwide."
    >
      <div className="card p-7 space-y-4 text-sm leading-relaxed text-slate-600 dark:text-slate-300">
        <p>
          EDUVAULT was engineered to solve one of global education&apos;s hardest operational challenges: collecting, processing, archiving, sharing, and verifying authentic academic records across borders and decades.
        </p>
        <p>
          Whether an institution operates on a 3-term secondary calendar, a semester credit-unit system, ECTS, UK Honours, or a 4.0/5.0 GPA scale, EDUVAULT adapts through institution-configurable grading rules, multi-level examination approval workflows, and Ed25519 asymmetric cryptographic signing.
        </p>
      </div>
      <div className="grid gap-5 sm:grid-cols-3">
        {[
          { icon: Building2, title: 'Multi-Tenant Architecture', desc: 'Independent workspaces per institution with strict database and application isolation.' },
          { icon: GraduationCap, title: 'Lifetime Learner Access', desc: 'Published academic history remains accessible to students during enrollment and after graduation.' },
          { icon: FileCheck2, title: 'Zero-Trust Verification', desc: 'SHA-256 document hashing and Ed25519 signatures detect even a single-byte PDF modification.' },
        ].map(({ icon: Icon, title, desc }) => (
          <div key={title} className="card p-6">
            <Icon className="h-6 w-6 text-royal-600 mb-3" />
            <h2 className="font-bold text-slate-900 dark:text-white">{title}</h2>
            <p className="mt-2 text-xs text-slate-500 leading-relaxed">{desc}</p>
          </div>
        ))}
      </div>
    </PageContainer>
  );
}

export function SolutionsPage() {
  const audiences = [
    {
      id: 'institutions',
      icon: Building2,
      title: 'For Educational Institutions & Universities',
      points: [
        'Configure faculties, departments, programmes, classes, courses, and custom grading scales.',
        'Import historical or current student rosters and examination scores via CSV or Excel.',
        'Enforce Lecturer → Examination Officer → Registrar multi-level result approval before publication.',
        'Issue official QR-embedded, Ed25519-signed PDF transcripts and manage revocation registries.',
      ],
      cta: { label: 'Register Your Institution', to: '/register?role=institution_admin' },
    },
    {
      id: 'students',
      icon: GraduationCap,
      title: 'For Students & Alumni',
      points: [
        'View published semester/term results, course grades, GPA/CGPA trends, and academic standing.',
        'Request official transcripts and download cryptographically signed PDFs.',
        'Generate time-limited or one-time record-sharing links and revoke access at any moment.',
        'Control parent/guardian permissions and approve or deny employer verification requests.',
      ],
      cta: { label: 'Create Student Account', to: '/register?role=student' },
    },
    {
      id: 'parents',
      icon: Users,
      title: 'For Parents, Guardians & Sponsors',
      points: [
        'Link to authorized wards exclusively via student-generated invitation codes.',
        'Monitor published academic results, cumulative performance, and publication alerts.',
        'Manage multiple wards from a single account while respecting age-of-majority privacy controls.',
      ],
      cta: { label: 'Create Parent Account', to: '/register?role=parent' },
    },
    {
      id: 'employers',
      icon: ShieldCheck,
      title: 'For Employers, Admission Offices & Licensing Agencies',
      points: [
        'Verify QR codes or uploaded digital transcripts instantaneously against institutional public keys.',
        'Submit candidate-consented verification requests directly to issuing registrars.',
        'Maintain auditable verification reports for compliance and background screening.',
      ],
      cta: { label: 'Register Verifying Organization', to: '/register?role=employer' },
    },
  ];

  return (
    <PageContainer
      title="Solutions by Stakeholder"
      subtitle="Purpose-built portals for secondary schools, tertiary institutions, learners, families, employers, and international admission offices."
    >
      <div className="space-y-6">
        {audiences.map(({ id, icon: Icon, title, points, cta }) => (
          <div key={id} id={id} className="card p-7">
            <div className="flex items-center gap-3 mb-4">
              <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-royal-600/10 text-royal-600">
                <Icon className="h-5 w-5" />
              </div>
              <h2 className="text-lg font-bold text-slate-900 dark:text-white">{title}</h2>
            </div>
            <ul className="grid sm:grid-cols-2 gap-2.5 text-sm text-slate-600 dark:text-slate-300">
              {points.map((pt) => (
                <li key={pt} className="flex items-start gap-2">
                  <CheckCircle2 className="h-4 w-4 text-emerald-500 mt-0.5 shrink-0" />
                  <span>{pt}</span>
                </li>
              ))}
            </ul>
            <div className="mt-5">
              <Link to={cta.to} className="btn-primary text-xs">
                {cta.label}
              </Link>
            </div>
          </div>
        ))}
      </div>
    </PageContainer>
  );
}

export function SecurityTrustPage() {
  return (
    <PageContainer
      title="Security, Cryptography & Data Protection"
      subtitle="Defense-in-depth engineering designed around academic record immutability, tenant isolation, and global privacy regulations."
    >
      <div className="grid gap-5 sm:grid-cols-2">
        {[
          { title: 'Argon2id + Rotating Refresh Tokens + TOTP 2FA', desc: 'Passwords are hashed with Argon2id. Refresh tokens rotate on every use with automatic token-family revocation on reuse detection.' },
          { title: 'Ed25519 Signatures & SHA-256 Hashing', desc: 'Every approved institution receives an encrypted Ed25519 signing keypair. Official transcripts carry both a canonical JSON hash and a full PDF SHA-256 digest.' },
          { title: 'Fail-Closed Multi-Tenant Isolation', desc: 'Every query is scoped at the application layer and backed by fail-closed PostgreSQL Row-Level Security (RLS) policies.' },
          { title: 'Immutable Corrections & Append-Only Audit Logs', desc: 'Published results cannot be silently overwritten. Corrections require justification, registrar approval, version increments, and permanent audit records.' },
        ].map((item) => (
          <div key={item.title} className="card p-6">
            <Lock className="h-5 w-5 text-royal-600 mb-2" />
            <h2 className="font-bold text-slate-900 dark:text-white">{item.title}</h2>
            <p className="mt-2 text-xs text-slate-600 dark:text-slate-400 leading-relaxed">{item.desc}</p>
          </div>
        ))}
      </div>
      <div className="card p-6 text-xs text-slate-600 dark:text-slate-400 space-y-2">
        <h3 className="text-sm font-bold text-slate-900 dark:text-white">Jurisdictional Privacy & Retention Readiness</h3>
        <p>
          EDUVAULT provides configurable retention policies, minor privacy safeguards, consent-gated third-party disclosures, and user data export tools designed to support institutional compliance reviews under GDPR, UK GDPR, FERPA, and the Nigeria Data Protection Act (NDPA).
        </p>
      </div>
    </PageContainer>
  );
}

export function FaqContactPage() {
  const [submitted, setSubmitted] = useState(false);
  const faqs = [
    { q: 'Can a parent view a student record just by knowing their student ID?', a: 'Never. A student (or authorized institutional policy for minors) must generate a verified Guardian Invitation Code before any parent account can link.' },
    { q: 'Do students lose access to published results if an optional subscription expires?', a: 'No. Published academic results remain accessible to students regardless of optional premium transcript or delivery add-ons.' },
    { q: 'How does EDUVAULT detect altered PDF transcripts?', a: 'Uploading a PDF to the Public Verifier computes its SHA-256 digest and checks it against the institution-signed credential registry. Any modification fails verification immediately.' },
    { q: 'Does EDUVAULT force one country’s grading scale?', a: 'No. Every institution configures its own grade bands, grade points, pass marks, special statuses (INC, W, DEF, RESIT), and repeat policies.' },
  ];

  return (
    <PageContainer title="Frequently Asked Questions & Contact" subtitle="Answers to common institutional, student, and verification questions.">
      <div className="space-y-4">
        {faqs.map((f) => (
          <div key={f.q} className="card p-5">
            <h2 className="font-bold text-sm flex items-center gap-2 text-slate-900 dark:text-white">
              <HelpCircle className="h-4 w-4 text-royal-600 shrink-0" /> {f.q}
            </h2>
            <p className="mt-2 text-xs text-slate-600 dark:text-slate-300 leading-relaxed">{f.a}</p>
          </div>
        ))}
      </div>

      <div className="card p-7 max-w-xl">
        <h2 className="font-bold text-base flex items-center gap-2">
          <Mail className="h-4 w-4 text-royal-600" /> Contact Institutional Onboarding & Support
        </h2>
        {submitted ? (
          <p className="mt-4 text-sm text-emerald-600 font-medium">
            Thank you. Sign in to track support requests directly in your dashboard Support Center.
          </p>
        ) : (
          <form
            className="mt-4 space-y-3"
            onSubmit={(e) => {
              e.preventDefault();
              setSubmitted(true);
            }}
          >
            <input required placeholder="Your Name / Institution" className="input" />
            <input required type="email" placeholder="Official Email" className="input" />
            <textarea required rows={3} placeholder="How can our team assist your institution?" className="input" />
            <button type="submit" className="btn-primary">Send Inquiry</button>
          </form>
        )}
      </div>
    </PageContainer>
  );
}

export function LegalPage({ mode }: { mode: 'privacy' | 'terms' }) {
  return mode === 'privacy' ? (
    <PageContainer title="Privacy Policy" subtitle="How EDUVAULT protects personal and academic data across jurisdictions.">
      <div className="card p-7 space-y-4 text-sm text-slate-600 dark:text-slate-300 leading-relaxed">
        <p><strong>1. Data Minimization & Purpose Limitation:</strong> EDUVAULT processes academic, identity, and billing records strictly to deliver educational record management, transcript issuance, and authorized credential verification.</p>
        <p><strong>2. No Public Student Search:</strong> EDUVAULT never exposes unrestricted public student directories. Public verification endpoints validate cryptographic authenticity without exposing full academic histories.</p>
        <p><strong>3. Consent & Revocation:</strong> Candidate-consented employer verifications, guardian links, and student share links can be revoked by the holder, with every access logged in an append-only audit trail.</p>
        <p><strong>4. Retention & Data Rights:</strong> Users may export their profile data and request account deactivation while preserving lawful institutional archival obligations.</p>
      </div>
    </PageContainer>
  ) : (
    <PageContainer title="Terms and Conditions" subtitle="Platform terms governing institutions, students, guardians, and verifying organizations.">
      <div className="card p-7 space-y-4 text-sm text-slate-600 dark:text-slate-300 leading-relaxed">
        <p><strong>1. Institutional Authority:</strong> Educational institutions warrant that uploaded and published academic records are accurate and authorized by designated examination officers and registrars.</p>
        <p><strong>2. Prohibition of Fraud & Unauthorized Access:</strong> Submitting falsified accreditation documents, impersonating candidates, or attempting to access records without lawful authorization results in immediate suspension and audit reporting.</p>
        <p><strong>3. Subscriptions & Fees:</strong> Subscriptions and document fees are verified exclusively via server-side payment provider confirmations.</p>
      </div>
    </PageContainer>
  );
}
