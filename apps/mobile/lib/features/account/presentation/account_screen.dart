// Shared account profile, single-device sign-out, and multi-device session revocation screen.

import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/theme/vidya_tokens.dart';
import '../../../l10n/app_localizations.dart';
import '../../../shared/widgets/language_selector.dart';
import '../../../shared/widgets/vidya_components.dart';
import '../../auth/application/auth_controller.dart';
import '../../auth/domain/auth_models.dart';

/// Displays signed-in user details, school information, and session sign-out actions.
class AccountScreen extends ConsumerStatefulWidget {
  const AccountScreen({super.key});

  @override
  ConsumerState<AccountScreen> createState() => _AccountScreenState();
}

class _AccountScreenState extends ConsumerState<AccountScreen> {
  bool _signingOut = false;

  String _roleLabel(UserRole role, AppLocalizations l10n) => switch (role) {
        UserRole.teacher => l10n.roleTeacher,
        UserRole.parent => l10n.roleParent,
        UserRole.student => l10n.roleStudent,
        _ => l10n.userRoleFallback,
      };

  Future<void> _signOut() async {
    if (_signingOut) {
      return;
    }
    setState(() => _signingOut = true);
    await ref.read(authControllerProvider.notifier).signOut();
    if (mounted) {
      setState(() => _signingOut = false);
    }
  }

  Future<void> _confirmAndSignOutEverywhere() async {
    if (_signingOut) {
      return;
    }
    final l10n = AppLocalizations.of(context);
    final confirmed = await showDialog<bool>(
      context: context,
      barrierDismissible: false,
      builder: (dialogContext) {
        return AlertDialog(
          title: Text(l10n.signOutEverywhereConfirmTitle),
          content: Text(l10n.signOutEverywhereConfirmBody),
          actions: [
            TextButton(
              onPressed: () => Navigator.of(dialogContext).pop(false),
              child: Text(l10n.cancelButton),
            ),
            FilledButton(
              onPressed: () => Navigator.of(dialogContext).pop(true),
              style: FilledButton.styleFrom(backgroundColor: VidyaColors.error),
              child: Text(l10n.signOutButton),
            ),
          ],
        );
      },
    );

    if (confirmed != true || !mounted) {
      return;
    }

    setState(() => _signingOut = true);
    await ref.read(authControllerProvider.notifier).signOutEverywhere();
    if (mounted) {
      setState(() => _signingOut = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final authState = ref.watch(authControllerProvider);
    final user = authState.user;
    final school = authState.school;
    final studentProfile = authState.studentProfile;
    final theme = Theme.of(context);

    if (user == null) {
      return const SizedBox.shrink();
    }

    return SingleChildScrollView(
      padding: const EdgeInsets.all(VidyaSpacing.lg),
      child: Center(
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 480),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Text(l10n.accountTabLabel, style: theme.textTheme.headlineMedium),
              const SizedBox(height: VidyaSpacing.md),
              VidyaCard(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(user.fullName, style: theme.textTheme.titleLarge),
                    const SizedBox(height: VidyaSpacing.xs),
                    Text(
                      _roleLabel(user.role, l10n),
                      style: theme.textTheme.labelMedium?.copyWith(
                        color: VidyaColors.primary,
                      ),
                    ),
                    const Divider(height: 24),
                    if (school != null) ...[
                      _DetailRow(
                        label: l10n.schoolDetailLabel,
                        value: '${school.name} (${school.code})',
                      ),
                      const SizedBox(height: VidyaSpacing.sm),
                    ],
                    if (user.email != null) ...[
                      _DetailRow(label: l10n.emailDetailLabel, value: user.email!),
                      const SizedBox(height: VidyaSpacing.sm),
                    ],
                    if (user.phone != null) ...[
                      _DetailRow(label: l10n.phoneDetailLabel, value: user.phone!),
                      const SizedBox(height: VidyaSpacing.sm),
                    ],
                    if (studentProfile != null) ...[
                      _DetailRow(
                        label: l10n.admissionNumberDetailLabel,
                        value: studentProfile.admissionNumber,
                      ),
                      const SizedBox(height: VidyaSpacing.sm),
                      _DetailRow(
                        label: l10n.cardCodeDetailLabel,
                        value: studentProfile.studentCardCode,
                      ),
                    ],
                  ],
                ),
              ),
              const SizedBox(height: VidyaSpacing.md),
              const VidyaCard(
                child: LanguageSelector(),
              ),
              const SizedBox(height: VidyaSpacing.lg),
              OutlinedButton.icon(
                onPressed: _signingOut ? null : _signOut,
                icon: const Icon(Icons.logout_outlined),
                label: Text(l10n.signOutButton),
              ),
              const SizedBox(height: VidyaSpacing.sm),
              TextButton.icon(
                onPressed: _signingOut ? null : _confirmAndSignOutEverywhere,
                icon: const Icon(Icons.devices_other_outlined, color: VidyaColors.error),
                label: Text(
                  l10n.signOutEverywhereButton,
                  style: theme.textTheme.labelMedium?.copyWith(color: VidyaColors.error),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _DetailRow extends StatelessWidget {
  const _DetailRow({required this.label, required this.value});

  final String label;
  final String value;

  @override
  Widget build(BuildContext context) {
    return Row(
      mainAxisAlignment: MainAxisAlignment.spaceBetween,
      children: [
        Text(label, style: Theme.of(context).textTheme.bodySmall),
        const SizedBox(width: VidyaSpacing.sm),
        Flexible(
          child: Text(
            value,
            textAlign: TextAlign.end,
            style: Theme.of(context).textTheme.bodyMedium,
          ),
        ),
      ],
    );
  }
}
