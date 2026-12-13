import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import '../l10n/app_l10n.dart';
import '../network/api_client.dart';

class MobileShell extends ConsumerWidget {
  final int currentIndex;
  final Widget child;

  const MobileShell({
    super.key,
    required this.currentIndex,
    required this.child,
  });

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final user = ref.watch(currentUserProvider);
    final role = (user?['role'] as String? ?? 'student').toLowerCase();
    final isParent = role == 'parent';

    final destinations = isParent
        ? [
            _NavItem('/guardian', Icons.family_restroom_outlined, Icons.family_restroom, tr(ref, 'nav_guardian')),
            _NavItem('/verify', Icons.qr_code_scanner_outlined, Icons.qr_code_scanner, tr(ref, 'nav_verify')),
            _NavItem('/notifications', Icons.notifications_outlined, Icons.notifications, tr(ref, 'nav_alerts')),
            _NavItem('/settings', Icons.settings_outlined, Icons.settings, tr(ref, 'nav_settings')),
          ]
        : [
            _NavItem('/home', Icons.dashboard_outlined, Icons.dashboard, tr(ref, 'nav_home')),
            _NavItem('/transcripts', Icons.description_outlined, Icons.description, tr(ref, 'nav_transcripts')),
            _NavItem('/verify', Icons.qr_code_scanner_outlined, Icons.qr_code_scanner, tr(ref, 'nav_verify')),
            _NavItem('/notifications', Icons.notifications_outlined, Icons.notifications, tr(ref, 'nav_alerts')),
            _NavItem('/settings', Icons.settings_outlined, Icons.settings, tr(ref, 'nav_settings')),
          ];

    final safeIdx = currentIndex.clamp(0, destinations.length - 1);

    return Scaffold(
      body: child,
      bottomNavigationBar: NavigationBar(
        selectedIndex: safeIdx,
        onDestinationSelected: (idx) => context.go(destinations[idx].route),
        destinations: [
          for (final d in destinations)
            NavigationDestination(
              icon: Icon(d.icon),
              selectedIcon: Icon(d.selectedIcon),
              label: d.label,
            ),
        ],
      ),
    );
  }
}

class _NavItem {
  final String route;
  final IconData icon;
  final IconData selectedIcon;
  final String label;
  const _NavItem(this.route, this.icon, this.selectedIcon, this.label);
}
