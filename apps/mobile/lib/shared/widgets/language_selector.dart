// Reusable registry-driven language switcher reading LocaleRegistry without hardcoded locales.

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/localization/locale_controller.dart';
import '../../core/localization/locale_registry.dart';
import '../../core/theme/vidya_tokens.dart';
import '../../l10n/app_localizations.dart';

/// Displays all languages registered in `LocaleRegistry` and switches active locale live.
///
/// Selecting a chip updates `LocaleController` and persists the preference in SharedPreferences.
class LanguageSelector extends ConsumerWidget {
  const LanguageSelector({
    super.key,
    this.compact = false,
  });

  /// Compact inline bar for the Sign In screen header area; expanded card layout for Account.
  final bool compact;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final localeState = ref.watch(localeControllerProvider);
    final controller = ref.read(localeControllerProvider.notifier);
    final theme = Theme.of(context);

    if (compact) {
      return Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          const Icon(
            Icons.translate_outlined,
            size: 18,
            color: VidyaColors.textSecondary,
          ),
          const SizedBox(width: VidyaSpacing.xs),
          Semantics(
            label: l10n.languageLabel,
            child: DropdownButtonHideUnderline(
              child: DropdownButton<String>(
                key: const ValueKey('language-selector-dropdown'),
                value: localeState.languageCode,
                isDense: true,
                borderRadius: BorderRadius.circular(VidyaRadii.md),
                items: [
                  for (final entry in LocaleRegistry.supportedEntries)
                    DropdownMenuItem<String>(
                      value: entry.languageCode,
                      child: Text(
                        entry.nativeName,
                        style: theme.textTheme.labelMedium,
                      ),
                    ),
                ],
                onChanged: (selectedCode) {
                  if (selectedCode != null) {
                    controller.selectLanguage(selectedCode);
                  }
                },
              ),
            ),
          ),
        ],
      );
    }

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Row(
          children: [
            const Icon(
              Icons.translate_outlined,
              size: 20,
              color: VidyaColors.primary,
            ),
            const SizedBox(width: VidyaSpacing.sm),
            Text(l10n.languageLabel, style: theme.textTheme.titleMedium),
          ],
        ),
        const SizedBox(height: VidyaSpacing.xs),
        Text(
          l10n.languageHint,
          style: theme.textTheme.bodySmall?.copyWith(color: VidyaColors.textSecondary),
        ),
        const SizedBox(height: VidyaSpacing.sm),
        Wrap(
          spacing: VidyaSpacing.sm,
          runSpacing: VidyaSpacing.xs,
          children: [
            for (final entry in LocaleRegistry.supportedEntries)
              ChoiceChip(
                key: ValueKey('language-chip-${entry.languageCode}'),
                label: Text(entry.nativeName),
                selected: entry.languageCode == localeState.languageCode,
                onSelected: (_) => controller.selectLanguage(entry.languageCode),
              ),
          ],
        ),
      ],
    );
  }
}
