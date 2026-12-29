// Section selection view for the Teacher Attendance navigation tab.

import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/theme/vidya_tokens.dart';
import '../../../shared/widgets/vidya_components.dart';
import '../application/teacher_today_controller.dart';

/// Lists assigned sections so the teacher can open attendance directly from the Attendance tab.
class TeacherAttendancePickerScreen extends ConsumerWidget {
  const TeacherAttendancePickerScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final todayState = ref.watch(teacherTodayControllerProvider);
    final theme = Theme.of(context);

    return RefreshIndicator(
      onRefresh: () => ref.read(teacherTodayControllerProvider.notifier).loadSections(),
      child: ListView(
        physics: const AlwaysScrollableScrollPhysics(),
        padding: const EdgeInsets.all(VidyaSpacing.lg),
        children: [
          Center(
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 520),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Text('Daily Attendance', style: theme.textTheme.headlineMedium),
                  const SizedBox(height: VidyaSpacing.xs),
                  Text(
                    'Choose an assigned section to scan student cards or save roster attendance.',
                    style: theme.textTheme.bodyMedium?.copyWith(
                      color: VidyaColors.textSecondary,
                    ),
                  ),
                  const SizedBox(height: VidyaSpacing.lg),
                  if (todayState.isLoading && todayState.sections.isEmpty)
                    const Padding(
                      padding: EdgeInsets.symmetric(vertical: VidyaSpacing.xl),
                      child: Center(child: CircularProgressIndicator()),
                    )
                  else if (todayState.errorMessage != null)
                    VidyaAlertBanner(
                      variant: VidyaAlertVariant.error,
                      title: 'Could not load sections',
                      message: todayState.errorMessage!,
                    )
                  else if (todayState.sections.isEmpty)
                    VidyaCard(
                      child: Text(
                        'No sections are assigned to your account.',
                        style: theme.textTheme.bodyMedium,
                      ),
                    )
                  else
                    for (final section in todayState.sections) ...[
                      VidyaCard(
                        child: InkWell(
                          onTap: () =>
                              context.push('/teacher/sections/${section.sectionId}/attendance'),
                          borderRadius: BorderRadius.circular(VidyaRadii.md),
                          child: Row(
                            children: [
                              Expanded(
                                child: Column(
                                  crossAxisAlignment: CrossAxisAlignment.start,
                                  children: [
                                    Text(section.displayName, style: theme.textTheme.titleMedium),
                                    const SizedBox(height: VidyaSpacing.xs),
                                    Text(
                                      '${section.academicYearName} · ${section.assignmentRole.label}',
                                      style: theme.textTheme.bodySmall,
                                    ),
                                  ],
                                ),
                              ),
                              const Icon(Icons.chevron_right, color: VidyaColors.textSecondary),
                            ],
                          ),
                        ),
                      ),
                      const SizedBox(height: VidyaSpacing.sm),
                    ],
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }
}
