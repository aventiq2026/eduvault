import React, { Suspense, lazy } from 'react';
import { Navigate, Route, Routes } from 'react-router-dom';
import { useAuth } from './context/AuthContext';
import { LandingPage } from './pages/LandingPage';

const LoginPage = lazy(() => import('./pages/AuthPages').then((m) => ({ default: m.LoginPage })));
const RegisterPage = lazy(() => import('./pages/AuthPages').then((m) => ({ default: m.RegisterPage })));
const ForgotPasswordPage = lazy(() => import('./pages/AuthPages').then((m) => ({ default: m.ForgotPasswordPage })));
const ResetPasswordPage = lazy(() => import('./pages/AuthPages').then((m) => ({ default: m.ResetPasswordPage })));
const VerifyEmailPage = lazy(() => import('./pages/AuthPages').then((m) => ({ default: m.VerifyEmailPage })));
const InstitutionOnboardingPage = lazy(() =>
  import('./pages/AuthPages').then((m) => ({ default: m.InstitutionOnboardingPage }))
);
const VerifyPage = lazy(() => import('./pages/VerifyPage').then((m) => ({ default: m.VerifyPage })));
const SharedCredentialPage = lazy(() =>
  import('./pages/SharedCredentialPage').then((m) => ({ default: m.SharedCredentialPage }))
);
const CheckoutCallbackPage = lazy(() =>
  import('./pages/CheckoutCallbackPage').then((m) => ({ default: m.CheckoutCallbackPage }))
);
const AboutPage = lazy(() => import('./pages/MarketingPages').then((m) => ({ default: m.AboutPage })));
const SolutionsPage = lazy(() => import('./pages/MarketingPages').then((m) => ({ default: m.SolutionsPage })));
const SecurityTrustPage = lazy(() => import('./pages/MarketingPages').then((m) => ({ default: m.SecurityTrustPage })));
const FaqContactPage = lazy(() => import('./pages/MarketingPages').then((m) => ({ default: m.FaqContactPage })));
const LegalPage = lazy(() => import('./pages/MarketingPages').then((m) => ({ default: m.LegalPage })));

const InstitutionDashboard = lazy(() =>
  import('./pages/dashboards/InstitutionDashboard').then((m) => ({ default: m.InstitutionDashboard }))
);
const ExamOfficerDashboard = lazy(() =>
  import('./pages/dashboards/ExamOfficerDashboard').then((m) => ({ default: m.ExamOfficerDashboard }))
);
const LecturerDashboard = lazy(() =>
  import('./pages/dashboards/LecturerDashboard').then((m) => ({ default: m.LecturerDashboard }))
);
const StudentDashboard = lazy(() =>
  import('./pages/dashboards/StudentDashboard').then((m) => ({ default: m.StudentDashboard }))
);
const ParentDashboard = lazy(() =>
  import('./pages/dashboards/ParentDashboard').then((m) => ({ default: m.ParentDashboard }))
);
const EmployerDashboard = lazy(() =>
  import('./pages/dashboards/EmployerDashboard').then((m) => ({ default: m.EmployerDashboard }))
);
const SuperAdminDashboard = lazy(() =>
  import('./pages/dashboards/SuperAdminDashboard').then((m) => ({ default: m.SuperAdminDashboard }))
);

function FallbackLoader() {
  return (
    <div className="min-h-screen flex items-center justify-center text-sm text-slate-500">
      Loading EDUVAULT...
    </div>
  );
}

function RoleDashboardRouter() {
  const { user, loading } = useAuth();
  if (loading) return <FallbackLoader />;
  if (!user) return <Navigate to="/login" replace />;

  if (['super_admin', 'finance_officer', 'support_officer', 'security_admin'].includes(user.role)) {
    return <SuperAdminDashboard />;
  }
  if (['institution_admin', 'registrar', 'hod'].includes(user.role)) {
    return <InstitutionDashboard />;
  }
  if (user.role === 'exam_officer') {
    return <ExamOfficerDashboard />;
  }
  if (user.role === 'lecturer') {
    return <LecturerDashboard />;
  }
  if (user.role === 'parent') {
    return <ParentDashboard />;
  }
  if (['employer', 'verifying_org'].includes(user.role)) {
    return <EmployerDashboard />;
  }
  return <StudentDashboard />;
}

export default function App() {
  return (
    <Suspense fallback={<FallbackLoader />}>
      <Routes>
        <Route path="/" element={<LandingPage />} />
        <Route path="/about" element={<AboutPage />} />
        <Route path="/solutions" element={<SolutionsPage />} />
        <Route path="/security" element={<SecurityTrustPage />} />
        <Route path="/faq" element={<FaqContactPage />} />
        <Route path="/privacy" element={<LegalPage mode="privacy" />} />
        <Route path="/terms" element={<LegalPage mode="terms" />} />
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
        <Route path="/forgot-password" element={<ForgotPasswordPage />} />
        <Route path="/reset-password" element={<ResetPasswordPage />} />
        <Route path="/verify-email" element={<VerifyEmailPage />} />
        <Route path="/institution-onboarding" element={<InstitutionOnboardingPage />} />
        <Route path="/verify" element={<VerifyPage />} />
        <Route path="/verify/:code" element={<VerifyPage />} />
        <Route path="/shared/:token" element={<SharedCredentialPage />} />
        <Route path="/billing/checkout" element={<CheckoutCallbackPage />} />
        <Route path="/dashboard/*" element={<RoleDashboardRouter />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </Suspense>
  );
}
