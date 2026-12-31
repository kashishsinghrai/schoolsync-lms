// Stitch-aligned Teacher Today landing screen listing actively assigned sections.

import 'package:go_router/go_router.dart';
import 'package:intl/intl.dart';
import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/theme/vidya_tokens.dart';
import '../../../l10n/app_localizations.dart';
import '../../../shared/widgets/vidya_components.dart';
import '../../auth/application/auth_controller.dart';
import '../application/teacher_today_controller.dart';
import '../domain/teacher_models.dart';

/// Displays assigned sections with direct navigation into daily attendance marking.
class TeacherTodayScreen extends ConsumerWidget {
  const TeacherTodayScreen({super.key});

  String _firstName(String fullName) {
    final trimmed = fullName.trim();
    if (trimmed.isEmpty) {
      return 'Teacher';
    }
    return trimmed.split(RegExp(r'\s+')).first;
  }

  String _sectionCountLabel(int count) =>
      count == 1 ? '1 active section assigned' : '$count active sections assigned';

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final authState = ref.watch(authControllerProvider);
    final todayState = ref.watch(teacherTodayControllerProvider);
    final theme = Theme.of(context);
    final user = authState.user;
    final school = authState.school;
    final dateBadge = DateFormat('d MMM').format(DateTime.now());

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
                  Row(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              'Hello, ${_firstName(user?.fullName ?? '')}',
                              style: theme.textTheme.displaySmall,
                            ),
                            const SizedBox(height: VidyaSpacing.xs),
                            Text(
                              school != null
                                  ? '${school.name} · ${_sectionCountLabel(todayState.sections.length)}'
                                  : _sectionCountLabel(todayState.sections.length),
                              style: theme.textTheme.bodyMedium?.copyWith(
                                color: VidyaColors.textSecondary,
                              ),
                            ),
                          ],
                        ),
                      ),
                      const SizedBox(width: VidyaSpacing.sm),
                      Container(
                        padding: const EdgeInsets.symmetric(
                          horizontal: VidyaSpacing.sm + 4,
                          vertical: VidyaSpacing.xs + 2,
                        ),
                        decoration: BoxDecoration(
                          color: VidyaColors.goldSoft,
                          borderRadius: BorderRadius.circular(VidyaRadii.pill),
                          border: Border.all(color: VidyaColors.goldBorder),
                        ),
                        child: Text(
                          dateBadge,
                          style: VidyaTypography.tabular(theme.textTheme.labelSmall!).copyWith(
                            color: VidyaColors.textPrimary,
                            fontWeight: FontWeight.w700,
                          ),
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: VidyaSpacing.lg),
                  Text('Assigned Sections', style: theme.textTheme.titleLarge),
                  const SizedBox(height: VidyaSpacing.sm),
                  if (todayState.isLoading && todayState.sections.isEmpty)
                    const Padding(
                      padding: EdgeInsets.symmetric(vertical: VidyaSpacing.xl),
                      child: Center(child: CircularProgressIndicator()),
                    )
                  else if (todayState.errorMessage != null)
                    Column(
                      crossAxisAlignment: CrossAxisAlignment.stretch,
                      children: [
                        VidyaAlertBanner(
                          variant: VidyaAlertVariant.error,
                          title: 'Could not load sections',
                          message: todayState.errorMessage!,
                        ),
                        const SizedBox(height: VidyaSpacing.md),
                        OutlinedButton(
                          onPressed: () =>
                              ref.read(teacherTodayControllerProvider.notifier).loadSections(),
                          child: const Text('Try again'),
                        ),
                      ],
                    )
                  else if (todayState.sections.isEmpty)
                    VidyaCard(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text('No sections assigned yet', style: theme.textTheme.titleMedium),
                          const SizedBox(height: VidyaSpacing.xs),
                          Text(
                            'Ask your school administrator to assign your active classes and sections.',
                            style: theme.textTheme.bodySmall,
                          ),
                        ],
                      ),
                    )
                  else
                    for (final section in todayState.sections) ...[
                      _TeacherSectionCard(section: section),
                      const SizedBox(height: VidyaSpacing.md),
                    ],
                  const SizedBox(height: VidyaSpacing.sm),
                  VidyaCard(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.stretch,
                      children: [
                        Text(
                          'Answer open student questions',
                          style: theme.textTheme.bodyMedium,
                        ),
                        const SizedBox(height: VidyaSpacing.sm),
                        FilledButton.tonalIcon(
                          onPressed: () => context.push('/teacher/doubts'),
                          icon: const Icon(Icons.forum_outlined, size: 18),
                          label: Text(AppLocalizations.of(context).studentDoubtsTitle),
                        ),
                        const SizedBox(height: VidyaSpacing.sm),
                        OutlinedButton.icon(
                          onPressed: () => context.push('/teacher/concerns'),
                          icon: const Icon(Icons.support_agent_outlined, size: 18),
                          label: Text(AppLocalizations.of(context).assignedConcernsTitle),
                        ),
                      ],
                    ),
                  ),
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _TeacherSectionCard extends StatelessWidget {
  const _TeacherSectionCard({required this.section});

  final TeacherSectionSummary section;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final details = [
      section.academicYearName,
      if (section.roomLabel != null && section.roomLabel!.trim().isNotEmpty) section.roomLabel!,
    ].join(' · ');

    return VidyaCard(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(section.displayName, style: theme.textTheme.titleMedium),
                    const SizedBox(height: VidyaSpacing.xs),
                    Text(details, style: theme.textTheme.bodySmall),
                  ],
                ),
              ),
              const SizedBox(width: VidyaSpacing.sm),
              Container(
                padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                decoration: BoxDecoration(
                  color: VidyaColors.surfaceSubtle,
                  borderRadius: BorderRadius.circular(VidyaRadii.pill),
                  border: Border.all(color: VidyaColors.border),
                ),
                child: Text(
                  section.assignmentRole.label,
                  style: theme.textTheme.labelSmall,
                ),
              ),
            ],
          ),
          const SizedBox(height: VidyaSpacing.md),
          FilledButton.icon(
            onPressed: () => context.push('/teacher/sections/${section.sectionId}/attendance'),
            icon: const Icon(Icons.qr_code_scanner, size: 20),
            label: Text('Mark ${section.displayName} Attendance'),
          ),
          const SizedBox(height: VidyaSpacing.sm),
          OutlinedButton.icon(
            onPressed: () => context.push('/teacher/sections/${section.sectionId}/syllabus'),
            icon: const Icon(Icons.menu_book_outlined, size: 20),
            label: Text(AppLocalizations.of(context).syllabusPlanTitle),
          ),
          const SizedBox(height: VidyaSpacing.sm),
          OutlinedButton.icon(
            onPressed: () => context.push('/teacher/sections/${section.sectionId}/homework'),
            icon: const Icon(Icons.assignment_outlined, size: 20),
            label: Text(AppLocalizations.of(context).homeworkAndSubmissionsTitle),
          ),
          const SizedBox(height: VidyaSpacing.sm),
          Row(
            children: [
              Expanded(
                child: OutlinedButton.icon(
                  onPressed: () =>
                      context.push('/teacher/sections/${section.sectionId}/question-papers'),
                  icon: const Icon(Icons.description_outlined, size: 18),
                  label: Text(AppLocalizations.of(context).questionPaperBuilderTitle),
                ),
              ),
              const SizedBox(width: VidyaSpacing.sm),
              Expanded(
                child: OutlinedButton.icon(
                  onPressed: () => context.push('/teacher/sections/${section.sectionId}/marks'),
                  icon: const Icon(Icons.grading_outlined, size: 18),
                  label: Text(AppLocalizations.of(context).enterMarksTitle),
                ),
              ),
            ],
          ),
        ],
      ),
    );
  }
}
