// Startup splash, web-only admin redirect gate, and parental consent lock screens.

import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/theme/vidya_tokens.dart';
import '../../../l10n/app_localizations.dart';
import '../../../shared/widgets/vidya_components.dart';
import '../application/auth_controller.dart';

/// Displays while cold-start refresh verifies any existing encrypted refresh token.
class SplashScreen extends StatelessWidget {
  const SplashScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    return Scaffold(
      body: Center(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Container(
              width: 56,
              height: 56,
              decoration: BoxDecoration(
                color: VidyaColors.primarySoft,
                borderRadius: BorderRadius.circular(VidyaRadii.lg),
              ),
              child: const Icon(
                Icons.verified_user_outlined,
                color: VidyaColors.primary,
                size: 28,
              ),
            ),
            const SizedBox(height: VidyaSpacing.md),
            Text(l10n.appTitle, style: Theme.of(context).textTheme.titleLarge),
            const SizedBox(height: VidyaSpacing.md),
            const SizedBox(
              width: 24,
              height: 24,
              child: CircularProgressIndicator(strokeWidth: 2.5),
            ),
          ],
        ),
      ),
    );
  }
}

/// Guides School Admin and Platform Admin credentials cleanly toward the React web portal.
class WrongPortalScreen extends ConsumerWidget {
  const WrongPortalScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final notice = ref.watch(authControllerProvider).noticeMessage;

    return Scaffold(
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(VidyaSpacing.lg),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 420),
              child: VidyaCard(
                padding: const EdgeInsets.all(VidyaSpacing.lg),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    const Icon(
                      Icons.laptop_mac_outlined,
                      size: 44,
                      color: VidyaColors.primary,
                    ),
                    const SizedBox(height: VidyaSpacing.md),
                    Text(
                      l10n.wrongPortalTitle,
                      style: Theme.of(context).textTheme.headlineMedium,
                      textAlign: TextAlign.center,
                    ),
                    const SizedBox(height: VidyaSpacing.sm),
                    Text(
                      notice ?? l10n.wrongPortalMessage,
                      style: Theme.of(context).textTheme.bodyMedium?.copyWith(
                            color: VidyaColors.textSecondary,
                          ),
                      textAlign: TextAlign.center,
                    ),
                    const SizedBox(height: VidyaSpacing.lg),
                    FilledButton(
                      onPressed: () => ref
                          .read(authControllerProvider.notifier)
                          .acknowledgeNoticeAndReturnToSignIn(),
                      child: Text(l10n.backToSignIn),
                    ),
                  ],
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}

/// Explains why student portal access paused when parental data-processing consent is missing/revoked.
class ConsentBlockedScreen extends ConsumerWidget {
  const ConsentBlockedScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final notice = ref.watch(authControllerProvider).noticeMessage;

    return Scaffold(
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(VidyaSpacing.lg),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 420),
              child: VidyaCard(
                padding: const EdgeInsets.all(VidyaSpacing.lg),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    const Icon(
                      Icons.shield_outlined,
                      size: 44,
                      color: VidyaColors.warning,
                    ),
                    const SizedBox(height: VidyaSpacing.md),
                    Text(
                      l10n.consentLockedTitle,
                      style: Theme.of(context).textTheme.headlineMedium,
                      textAlign: TextAlign.center,
                    ),
                    const SizedBox(height: VidyaSpacing.sm),
                    Text(
                      notice ?? l10n.consentLockedMessage,
                      style: Theme.of(context).textTheme.bodyMedium?.copyWith(
                            color: VidyaColors.textSecondary,
                          ),
                      textAlign: TextAlign.center,
                    ),
                    const SizedBox(height: VidyaSpacing.lg),
                    FilledButton(
                      onPressed: () => ref
                          .read(authControllerProvider.notifier)
                          .acknowledgeNoticeAndReturnToSignIn(),
                      child: Text(l10n.backToSignIn),
                    ),
                  ],
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}
