// Minimal authenticated role landing screens free of unbuilt module links or internal terms.

import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/theme/vidya_tokens.dart';
import '../../../shared/widgets/vidya_components.dart';
import '../../auth/application/auth_controller.dart';
import '../../auth/domain/auth_models.dart';

/// Displays the signed-in Teacher, Parent, or Student overview card without placeholder dead tabs.
class RoleHomeScreen extends ConsumerWidget {
  const RoleHomeScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final authState = ref.watch(authControllerProvider);
    final user = authState.user;
    final school = authState.school;
    final studentProfile = authState.studentProfile;
    final theme = Theme.of(context);

    if (user == null) {
      return const SizedBox.shrink();
    }

    final (String title, String summary, IconData icon) = switch (user.role) {
      UserRole.teacher => (
          'Teacher Workspace',
          'Signed in to ${school?.name ?? 'your school'}. Your account is verified and ready.',
          Icons.school_outlined,
        ),
      UserRole.parent => (
          'Parent Portal',
          'Signed in to ${school?.name ?? 'your school'}. Linked child views stay protected by school and guardian permissions.',
          Icons.family_restroom_outlined,
        ),
      UserRole.student => (
          'Student Portal',
          'Signed in to ${school?.name ?? 'your school'}. Your student identity and access status are active.',
          Icons.badge_outlined,
        ),
      _ => (
          'Account Ready',
          'Signed in cleanly.',
          Icons.verified_user_outlined,
        ),
    };

    return SingleChildScrollView(
      padding: const EdgeInsets.all(VidyaSpacing.lg),
      child: Center(
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 480),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Text(
                'Welcome, ${user.fullName}',
                style: theme.textTheme.headlineMedium,
              ),
              const SizedBox(height: VidyaSpacing.xs),
              Text(
                school != null ? '${school.name} · ${school.code}' : 'VidyaSetu',
                style: theme.textTheme.bodySmall,
              ),
              const SizedBox(height: VidyaSpacing.lg),
              VidyaCard(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      children: [
                        Container(
                          width: 40,
                          height: 40,
                          decoration: BoxDecoration(
                            color: VidyaColors.primarySoft,
                            borderRadius: BorderRadius.circular(VidyaRadii.md),
                          ),
                          child: Icon(icon, color: VidyaColors.primary, size: 22),
                        ),
                        const SizedBox(width: VidyaSpacing.sm),
                        Expanded(
                          child: Text(title, style: theme.textTheme.titleLarge),
                        ),
                      ],
                    ),
                    const SizedBox(height: VidyaSpacing.sm),
                    Text(
                      summary,
                      style: theme.textTheme.bodyMedium?.copyWith(
                        color: VidyaColors.textSecondary,
                      ),
                    ),
                  ],
                ),
              ),
              if (user.role == UserRole.student && studentProfile != null) ...[
                const SizedBox(height: VidyaSpacing.md),
                VidyaCard(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text('Student Identity', style: theme.textTheme.titleMedium),
                      const SizedBox(height: VidyaSpacing.sm),
                      _IdentityRow(
                        label: 'Admission Number',
                        value: studentProfile.admissionNumber,
                      ),
                      const Divider(height: 20),
                      _IdentityRow(
                        label: 'Card Code',
                        value: studentProfile.studentCardCode,
                        tabular: true,
                      ),
                      if (studentProfile.gradeLevel != null) ...[
                        const Divider(height: 20),
                        _IdentityRow(
                          label: 'Grade',
                          value: 'Class ${studentProfile.gradeLevel}',
                        ),
                      ],
                    ],
                  ),
                ),
              ],
            ],
          ),
        ),
      ),
    );
  }
}

class _IdentityRow extends StatelessWidget {
  const _IdentityRow({
    required this.label,
    required this.value,
    this.tabular = false,
  });

  final String label;
  final String value;
  final bool tabular;

  @override
  Widget build(BuildContext context) {
    final valueStyle = Theme.of(context).textTheme.bodyMedium?.copyWith(
          fontWeight: FontWeight.w600,
        );
    return Row(
      mainAxisAlignment: MainAxisAlignment.spaceBetween,
      children: [
        Text(label, style: Theme.of(context).textTheme.bodySmall),
        const SizedBox(width: VidyaSpacing.sm),
        Flexible(
          child: Text(
            value,
            textAlign: TextAlign.end,
            style: tabular && valueStyle != null
                ? VidyaTypography.tabular(valueStyle)
                : valueStyle,
          ),
        ),
      ],
    );
  }
}
