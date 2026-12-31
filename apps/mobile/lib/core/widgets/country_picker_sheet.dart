import 'package:flutter/material.dart';
import '../data/world_countries.dart';

Future<WorldCountry?> showWorldCountryPicker(
  BuildContext context, {
  required String title,
  WorldCountry? selected,
  bool showDialCode = false,
}) {
  return showModalBottomSheet<WorldCountry>(
    context: context,
    isScrollControlled: true,
    useSafeArea: true,
    shape: const RoundedRectangleBorder(
      borderRadius: BorderRadius.vertical(top: Radius.circular(20)),
    ),
    builder: (ctx) => _CountryPickerSheet(
      title: title,
      selected: selected,
      showDialCode: showDialCode,
    ),
  );
}

class _CountryPickerSheet extends StatefulWidget {
  final String title;
  final WorldCountry? selected;
  final bool showDialCode;

  const _CountryPickerSheet({
    required this.title,
    required this.selected,
    required this.showDialCode,
  });

  @override
  State<_CountryPickerSheet> createState() => _CountryPickerSheetState();
}

class _CountryPickerSheetState extends State<_CountryPickerSheet> {
  String _query = '';

  @override
  Widget build(BuildContext context) {
    final q = _query.trim().toLowerCase();
    final filtered = q.isEmpty
        ? worldCountries
        : worldCountries.where((c) {
            return c.name.toLowerCase().contains(q) ||
                c.code.toLowerCase().contains(q) ||
                c.dialCode.toLowerCase().contains(q) ||
                c.currency.toLowerCase().contains(q);
          }).toList();

    return DraggableScrollableSheet(
      initialChildSize: 0.78,
      minChildSize: 0.5,
      maxChildSize: 0.94,
      expand: false,
      builder: (context, scrollCtrl) {
        return Column(
          children: [
            const SizedBox(height: 10),
            Container(
              width: 40,
              height: 4,
              decoration: BoxDecoration(
                color: Theme.of(context).dividerColor,
                borderRadius: BorderRadius.circular(2),
              ),
            ),
            Padding(
              padding: const EdgeInsets.fromLTRB(16, 14, 16, 8),
              child: Text(
                widget.title,
                style: const TextStyle(fontSize: 17, fontWeight: FontWeight.w700),
              ),
            ),
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 6),
              child: TextField(
                autofocus: true,
                decoration: InputDecoration(
                  hintText: widget.showDialCode
                      ? 'Search country, ISO code, or +dial code...'
                      : 'Search country or ISO code...',
                  prefixIcon: const Icon(Icons.search),
                  isDense: true,
                ),
                onChanged: (v) => setState(() => _query = v),
              ),
            ),
            Expanded(
              child: filtered.isEmpty
                  ? const Center(child: Text('No matching countries found.'))
                  : ListView.builder(
                      controller: scrollCtrl,
                      itemCount: filtered.length,
                      itemBuilder: (context, index) {
                        final c = filtered[index];
                        final isSelected = widget.selected?.code == c.code;
                        return ListTile(
                          leading: CircleAvatar(
                            radius: 16,
                            child: Text(
                              c.code,
                              style: const TextStyle(fontSize: 11, fontWeight: FontWeight.w700),
                            ),
                          ),
                          title: Text(
                            widget.showDialCode ? '${c.dialCode}  •  ${c.name}' : c.name,
                            style: TextStyle(
                              fontWeight: isSelected ? FontWeight.w700 : FontWeight.w500,
                            ),
                          ),
                          subtitle: Text(
                            widget.showDialCode ? '${c.code} • ${c.currency}' : '${c.code} • ${c.currency} • ${c.dialCode}',
                            style: const TextStyle(fontSize: 12),
                          ),
                          trailing: isSelected ? const Icon(Icons.check_circle, color: Colors.blue) : null,
                          onTap: () => Navigator.of(context).pop(c),
                        );
                      },
                    ),
            ),
          ],
        );
      },
    );
  }
}
