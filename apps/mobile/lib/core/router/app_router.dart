import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import '../../features/auth/login_screen.dart';
import '../../features/dashboard/student_home_screen.dart';
import '../../features/guardian/guardian_wards_screen.dart';
import '../../features/settings/settings_screen.dart';
import '../../features/transcripts/transcripts_screen.dart';
import '../../features/verify/qr_verify_screen.dart';

final appRouterProvider = Provider<GoRouter>((ref) {
  return GoRouter(
    initialLocation: '/login',
    routes: [
      GoRoute(path: '/login', builder: (_, __) => const LoginScreen()),
      GoRoute(path: '/home', builder: (_, __) => const StudentHomeScreen()),
      GoRoute(path: '/transcripts', builder: (_, __) => const TranscriptsScreen()),
      GoRoute(path: '/guardian', builder: (_, __) => const GuardianWardsScreen()),
      GoRoute(path: '/settings', builder: (_, __) => const SettingsScreen()),
      GoRoute(path: '/verify', builder: (_, __) => const QrVerifyScreen()),
    ],
  );
});
