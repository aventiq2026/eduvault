import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import '../../core/network/api_client.dart';
import '../../core/theme/app_theme.dart';
import '../../core/widgets/brand_logo.dart';
import '../../core/widgets/theme_toggle_button.dart';

final studentProfilesProvider = FutureProvider<List<dynamic>>((ref) async {
  final dio = ref.read(dioProvider);
  final cache = ref.read(offlineCacheProvider);
  try {
    final res = await dio.get('/student/profiles');
    final list = res.data as List<dynamic>;
    await cache.saveProfiles(list);
    return list;
  } catch (_) {
    final cached = await cache.readProfiles();
    if (cached.isNotEmpty) return cached;
    rethrow;
  }
});

class StudentHomeScreen extends ConsumerStatefulWidget {
  const StudentHomeScreen({super.key});

  @override
  ConsumerState<StudentHomeScreen> createState() => _StudentHomeScreenState();
}

class _StudentHomeScreenState extends ConsumerState<StudentHomeScreen> {
  int _selectedProfileIdx = 0;

  @override
  Widget build(BuildContext context) {
    final profilesAsync = ref.watch(studentProfilesProvider);

    return Scaffold(
      appBar: AppBar(
        title: const BrandLogo(size: 32, subtitle: 'Student Portal'),
        actions: [
          IconButton(
            tooltip: 'Billing & Plans',
            icon: const Icon(Icons.credit_card_outlined),
            onPressed: () => context.push('/billing'),
          ),
          const ThemeToggleButton(),
          IconButton(
            tooltip: 'Security & 2FA',
            icon: const Icon(Icons.shield_outlined),
            onPressed: () => context.push('/security'),
          ),
        ],
      ),
      body: profilesAsync.when(
        loading: () => const Center(child: CircularProgressIndicator()),
        error: (err, _) => Center(
          child: Padding(
            padding: const EdgeInsets.all(24),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                const Icon(Icons.cloud_off, size: 48, color: Colors.grey),
                const SizedBox(height: 12),
                Text(extractApiError(err, 'Unable to load academic records.'), textAlign: TextAlign.center),
                const SizedBox(height: 12),
                FilledButton(
                  onPressed: () => ref.invalidate(studentProfilesProvider),
                  child: const Text('Retry'),
                ),
              ],
            ),
          ),
        ),
        data: (profiles) {
          if (profiles.isEmpty) {
            return Center(
              child: Padding(
                padding: const EdgeInsets.all(24),
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    const Icon(Icons.school_outlined, size: 52, color: AppTheme.royalAccent),
                    const SizedBox(height: 12),
                    const Text('No linked institutional student profile yet.', textAlign: TextAlign.center, style: TextStyle(fontWeight: FontWeight.w600)),
                    const SizedBox(height: 8),
                    const Text('Ask your institution to register your email or claim your record on the web portal.', textAlign: TextAlign.center, style: TextStyle(fontSize: 13)),
                    const SizedBox(height: 16),
                    OutlinedButton(
                      onPressed: () => ref.invalidate(studentProfilesProvider),
                      child: const Text('Refresh'),
                    ),
                  ],
                ),
              ),
            );
          }

          final idx = _selectedProfileIdx.clamp(0, profiles.length - 1);
          final p = profiles[idx] as Map<String, dynamic>;
          final inst = p['institution'] as Map<String, dynamic>? ?? {};
          final student = p['student'] as Map<String, dynamic>? ?? {};
          final summary = p['summary'] as Map<String, dynamic>? ?? {};
          final periods = p['periods'] as List<dynamic>? ?? [];

          return RefreshIndicator(
            onRefresh: () async => ref.invalidate(studentProfilesProvider),
            child: ListView(
              padding: const EdgeInsets.all(16),
              children: [
                if (profiles.length > 1)
                  Padding(
                    padding: const EdgeInsets.only(bottom: 12),
                    child: DropdownButtonFormField<int>(
                      value: idx,
                      decoration: const InputDecoration(labelText: 'Institution Profile'),
                      items: [
                        for (int i = 0; i < profiles.length; i++)
                          DropdownMenuItem(
                            value: i,
                            child: Text((profiles[i]['institution']?['name'] ?? 'Institution').toString()),
                          ),
                      ],
                      onChanged: (v) => setState(() => _selectedProfileIdx = v ?? 0),
                    ),
                  ),
                Card(
                  child: Padding(
                    padding: const EdgeInsets.all(18),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Row(
                          mainAxisAlignment: MainAxisAlignment.spaceBetween,
                          children: [
                            Expanded(
                              child: Text(
                                (inst['name'] ?? '').toString(),
                                style: const TextStyle(fontWeight: FontWeight.w700, color: AppTheme.royalAccent),
                              ),
                            ),
                            StatusBadge(
                              label: (summary['standing'] ?? 'Active').toString(),
                              color: AppTheme.emerald,
                            ),
                          ],
                        ),
                        const SizedBox(height: 6),
                        Text(
                          (student['full_name'] ?? '').toString(),
                          style: const TextStyle(fontSize: 21, fontWeight: FontWeight.w800),
                        ),
                        const SizedBox(height: 4),
                        Text(
                          'ID: ${student['student_number'] ?? ''} • Level: ${student['current_level'] ?? 'N/A'}',
                          style: TextStyle(color: Theme.of(context).colorScheme.onSurfaceVariant, fontSize: 13),
                        ),
                        const SizedBox(height: 14),
                        Row(
                          children: [
                            _StatPill(label: 'CGPA', value: '${summary['cgpa'] ?? 0.0}'),
                            const SizedBox(width: 10),
                            _StatPill(label: 'Credits', value: '${summary['total_credits_earned'] ?? 0}'),
                            const SizedBox(width: 10),
                            _StatPill(label: 'Courses', value: '${summary['total_courses'] ?? 0}'),
                          ],
                        ),
                      ],
                    ),
                  ),
                ),
                const SizedBox(height: 12),
                Wrap(
                  spacing: 8,
                  runSpacing: 8,
                  children: [
                    ActionChip(
                      avatar: const Icon(Icons.description_outlined, size: 18),
                      label: const Text('Transcripts & PDF'),
                      onPressed: () => context.go('/transcripts'),
                    ),
                    ActionChip(
                      avatar: const Icon(Icons.family_restroom, size: 18),
                      label: const Text('Manage Guardians'),
                      onPressed: () => context.push('/student-guardians'),
                    ),
                    ActionChip(
                      avatar: const Icon(Icons.verified_user_outlined, size: 18),
                      label: const Text('Verification Consents'),
                      onPressed: () => context.push('/consents'),
                    ),
                  ],
                ),
                const SizedBox(height: 18),
                const Text('Academic Periods & Results', style: TextStyle(fontSize: 17, fontWeight: FontWeight.w700)),
                const SizedBox(height: 8),
                if (periods.isEmpty)
                  const Card(
                    child: Padding(
                      padding: EdgeInsets.all(20),
                      child: Text('No published academic results yet.'),
                    ),
                  )
                else
                  for (final period in periods)
                    _PeriodCard(period: period as Map<String, dynamic>),
              ],
            ),
          );
        },
      ),
    );
  }
}

class _StatPill extends StatelessWidget {
  final String label;
  final String value;
  const _StatPill({required this.label, required this.value});

  @override
  Widget build(BuildContext context) {
    return Expanded(
      child: Container(
        padding: const EdgeInsets.symmetric(vertical: 10, horizontal: 12),
        decoration: BoxDecoration(
          color: AppTheme.royalAccent.withValues(alpha: 0.08),
          borderRadius: BorderRadius.circular(10),
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(label, style: TextStyle(fontSize: 11, color: Theme.of(context).colorScheme.onSurfaceVariant)),
            const SizedBox(height: 2),
            Text(value, style: const TextStyle(fontSize: 17, fontWeight: FontWeight.w800)),
          ],
        ),
      ),
    );
  }
}

class _PeriodCard extends StatelessWidget {
  final Map<String, dynamic> period;
  const _PeriodCard({required this.period});

  @override
  Widget build(BuildContext context) {
    final results = period['results'] as List<dynamic>? ?? [];
    return Card(
      margin: const EdgeInsets.only(bottom: 10),
      child: ExpansionTile(
        title: Text(
          (period['period_label'] ?? period['session_name'] ?? 'Academic Period').toString(),
          style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 15),
        ),
        subtitle: Text('GPA: ${period['gpa'] ?? '—'} • Courses: ${results.length}'),
        children: [
          for (final r in results)
            ListTile(
              dense: true,
              title: Text('${r['course_code'] ?? ''} — ${r['course_title'] ?? ''}'),
              subtitle: Text('Score: ${r['total_score'] ?? '—'} • Units: ${r['credit_units'] ?? '—'}'),
              trailing: StatusBadge(
                label: (r['grade'] ?? '—').toString(),
                color: AppTheme.royalAccent,
              ),
            ),
        ],
      ),
    );
  }
}
