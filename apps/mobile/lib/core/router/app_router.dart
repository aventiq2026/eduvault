import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import '../network/api_client.dart';
import '../widgets/mobile_shell.dart';
import '../../features/auth/forgot_password_screen.dart';
import '../../features/auth/login_screen.dart';
import '../../features/auth/register_screen.dart';
import '../../features/auth/security_screen.dart';
import '../../features/billing/billing_screen.dart';
import '../../features/dashboard/student_home_screen.dart';
import '../../features/guardian/consents_screen.dart';
import '../../features/guardian/guardian_wards_screen.dart';
import '../../features/guardian/student_guardians_screen.dart';
import '../../features/notifications/notifications_screen.dart';
import '../../features/settings/settings_screen.dart';
import '../../features/transcripts/transcripts_screen.dart';
import '../../features/verify/qr_verify_screen.dart';

final appRouterProvider = Provider<GoRouter>((ref) {
  return GoRouter(
    initialLocation: '/login',
    routes: [
      GoRoute(path: '/login', builder: (_, __) => const LoginScreen()),
      GoRoute(path: '/register', builder: (_, __) => const RegisterScreen()),
      GoRoute(path: '/forgot-password', builder: (_, __) => const ForgotPasswordScreen()),
      GoRoute(path: '/security', builder: (_, __) => const SecurityScreen()),
      GoRoute(path: '/billing', builder: (_, __) => const BillingScreen()),
      GoRoute(path: '/student-guardians', builder: (_, __) => const StudentGuardiansScreen()),
      GoRoute(path: '/consents', builder: (_, __) => const ConsentsScreen()),
      ShellRoute(
        builder: (context, state, child) {
          final loc = state.matchedLocation;
          final user = ref.watch(currentUserProvider);
          final isParent = (user?['role'] as String? ?? 'student').toLowerCase() == 'parent';

          int idx = 0;
          if (isParent) {
            if (loc == '/verify') idx = 1;
            if (loc == '/notifications') idx = 2;
            if (loc == '/settings') idx = 3;
          } else {
            if (loc == '/transcripts') idx = 1;
            if (loc == '/verify') idx = 2;
            if (loc == '/notifications') idx = 3;
            if (loc == '/settings') idx = 4;
          }
          return MobileShell(currentIndex: idx, child: child);
        },
        routes: [
          GoRoute(path: '/home', builder: (_, __) => const StudentHomeScreen()),
          GoRoute(path: '/transcripts', builder: (_, __) => const TranscriptsScreen()),
          GoRoute(path: '/guardian', builder: (_, __) => const GuardianWardsScreen()),
          GoRoute(path: '/verify', builder: (_, __) => const QrVerifyScreen()),
          GoRoute(path: '/notifications', builder: (_, __) => const NotificationsScreen()),
          GoRoute(path: '/settings', builder: (_, __) => const SettingsScreen()),
        ],
      ),
    ],
  );
});
