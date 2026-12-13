import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import '../../core/network/api_client.dart';

final studentProfilesProvider = FutureProvider<List<dynamic>>((ref) async {
  final dio = ref.read(dioProvider);
  final cache = ref.read(offlineCacheProvider);
  try {
    final res = await dio.get('/student/profiles');
    final list = res.data as List<dynamic>;
    await cache.saveProfiles(list);
    return list;
  } catch (_) {
    // Offline fallback to encrypted local cache of previously downloaded authorized records
    final cached = await cache.readProfiles();
    if (cached.isNotEmpty) return cached;
    rethrow;
  }
});

class StudentHomeScreen extends ConsumerWidget {
  const StudentHomeScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final profilesAsync = ref.watch(studentProfilesProvider);

    return Scaffold(
      appBar: AppBar(
        title: const Text('EDUVAULT Records'),
        actions: [
          IconButton(
            tooltip: 'Transcripts & Share',
            icon: const Icon(Icons.description_outlined),
            onPressed: () => context.push('/transcripts'),
          ),
          IconButton(
            tooltip: 'Guardian Portal',
            icon: const Icon(Icons.family_restroom),
            onPressed: () => context.push('/guardian'),
          ),
          IconButton(
            tooltip: 'QR Verifier',
            icon: const Icon(Icons.qr_code_scanner),
            onPressed: () => context.push('/verify'),
          ),
          IconButton(
            tooltip: 'Settings & Theme',
            icon: const Icon(Icons.settings_outlined),
            onPressed: () => context.push('/settings'),
          ),
        ],
      ),
      body: profilesAsync.when(
        loading: () => const Center(child: CircularProgressIndicator()),
        error: (err, _) => Center(child: Text('Error loading records: $err')),
        data: (profiles) {
          if (profiles.isEmpty) {
            return const Center(child: Text('No linked institutional student profile yet.'));
          }
          final p = profiles.first as Map<String, dynamic>;
          final summary = p['summary'] as Map<String, dynamic>? ?? {};
          final periods = p['periods'] as List<dynamic>? ?? [];

          return ListView(
            padding: const EdgeInsets.all(16),
            children: [
              Card(
                child: Padding(
                  padding: const EdgeInsets.all(16),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        p['institution']?['name'] ?? '',
                        style: const TextStyle(fontWeight: FontWeight.w600, color: Color(0xFF2563EB)),
                      ),
                      const SizedBox(height: 4),
                      Text(
                        p['student']?['full_name'] ?? '',
                        style: const TextStyle(fontSize: 22, fontWeight: FontWeight.w800),
                      ),
                      Text('ID: ${p['student']?['student_number'] ?? ''} • CGPA: ${summary['cgpa'] ?? 0.0}'),
                      Text('Standing: ${summary['standing'] ?? 'Active'}'),
                    ],
                  ),
                ),
              ),
              const SizedBox(height: 16),
              const Text('Published Academic Periods', style: TextStyle(fontSize: 16, fontWeight: FontWeight.bold)),
              const SizedBox(height: 8),
              ...periods.map((period) {
                final courses = period['courses'] as List<dynamic>? ?? [];
                return Card(
                  margin: const EdgeInsets.only(bottom: 12),
                  child: ExpansionTile(
                    title: Text('${period['session_name']} — ${period['period_name']}'),
                    subtitle: Text('Period GPA: ${period['gpa']}'),
                    children: courses
                        .map(
                          (c) => ListTile(
                            title: Text('${c['course_code']} • ${c['course_title']}'),
                            trailing: Text(
                              '${c['grade']} (${c['total_score']})',
                              style: const TextStyle(fontWeight: FontWeight.bold),
                            ),
                          ),
                        )
                        .toList(),
                  ),
                );
              }),
            ],
          );
        },
      ),
    );
  }
}
