// Reusable active child selector for Parents linked to one or more students.

import 'package:material_ui/material_ui.dart';

import '../../../core/theme/vidya_tokens.dart';
import '../../../shared/widgets/vidya_components.dart';
import '../domain/parent_models.dart';

/// Displays the selected child's summary and lets multi-child parents switch children cleanly.
class ParentChildSwitcher extends StatelessWidget {
  const ParentChildSwitcher({
    super.key,
    required this.children,
    required this.selectedChild,
    required this.onSelectChild,
  });

  final List<ParentChild> children;
  final ParentChild? selectedChild;
  final ValueChanged<String> onSelectChild;

  @override
  Widget build(BuildContext context) {
    final active = selectedChild;
    if (active == null) {
      return const SizedBox.shrink();
    }

    final theme = Theme.of(context);
    return VidyaCard(
      padding: const EdgeInsets.all(VidyaSpacing.md),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              CircleAvatar(
                radius: 20,
                backgroundColor: VidyaColors.primarySoft,
                foregroundColor: VidyaColors.primary,
                child: Text(
                  active.fullName.trim().isNotEmpty
                      ? active.fullName.trim()[0].toUpperCase()
                      : 'S',
                  style: theme.textTheme.titleMedium?.copyWith(
                    color: VidyaColors.primary,
                  ),
                ),
              ),
              const SizedBox(width: VidyaSpacing.md),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(active.fullName, style: theme.textTheme.titleMedium),
                    const SizedBox(height: 2),
                    Text(
                      '${active.subtitleLabel} · ${active.relationshipLabel}',
                      style: theme.textTheme.bodySmall?.copyWith(
                        color: VidyaColors.textSecondary,
                      ),
                    ),
                  ],
                ),
              ),
            ],
          ),
          if (children.length > 1) ...[
            const SizedBox(height: VidyaSpacing.md),
            Text(
              'Switch child (${children.length})',
              style: theme.textTheme.labelMedium?.copyWith(
                color: VidyaColors.textSecondary,
              ),
            ),
            const SizedBox(height: VidyaSpacing.xs),
            Wrap(
              spacing: VidyaSpacing.sm,
              runSpacing: VidyaSpacing.xs,
              children: [
                for (final child in children)
                  ChoiceChip(
                    key: ValueKey('child-switch-${child.studentId}'),
                    label: Text(child.fullName),
                    selected: child.studentId == active.studentId,
                    onSelected: (_) => onSelectChild(child.studentId),
                  ),
              ],
            ),
          ],
        ],
      ),
    );
  }
}
