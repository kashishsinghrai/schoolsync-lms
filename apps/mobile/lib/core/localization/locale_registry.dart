// Extensible registry mapping supported languages to script fonts, display labels, and date tags.

import 'package:material_ui/material_ui.dart';

import '../theme/vidya_tokens.dart';

/// Metadata describing one UI language option supported by VidyaSetu.
///
/// Adding a new language requires appending an entry here, providing `app_<code >.arb`,
/// and bundling any required script font files in `pubspec.yaml`.
class SupportedLocaleEntry {
  const SupportedLocaleEntry({
    required this.languageCode,
    required this.nativeName,
    required this.englishName,
    required this.primaryFontFamily,
    required this.fallbackFontFamilies,
    required this.intlLocaleTag,
  });

  final String languageCode;
  final String nativeName;
  final String englishName;
  final String primaryFontFamily;
  final List<String> fallbackFontFamilies;
  final String intlLocaleTag;

  Locale get locale => Locale(languageCode);
}

/// Central registry of supported application locales with safe English fallback.
abstract final class LocaleRegistry {
  static const String defaultLanguageCode = 'en';

  static const SupportedLocaleEntry defaultEntry = SupportedLocaleEntry(
    languageCode: 'en',
    nativeName: 'English',
    englishName: 'English',
    primaryFontFamily: VidyaTypography.primaryFamily,
    fallbackFontFamilies: VidyaTypography.fallbackFamilies,
    intlLocaleTag: 'en_IN',
  );

  static const List<SupportedLocaleEntry> supportedEntries = [
    defaultEntry,
    SupportedLocaleEntry(
      languageCode: 'hi',
      nativeName: 'हिन्दी',
      englishName: 'Hindi',
      primaryFontFamily: 'NotoSansDevanagari',
      fallbackFontFamilies: [VidyaTypography.primaryFamily],
      intlLocaleTag: 'hi_IN',
    ),
    SupportedLocaleEntry(
      languageCode: 'mr',
      nativeName: 'मराठी',
      englishName: 'Marathi',
      primaryFontFamily: 'NotoSansDevanagari',
      fallbackFontFamilies: [VidyaTypography.primaryFamily],
      intlLocaleTag: 'mr_IN',
    ),
  ];

  static List<Locale> get supportedLocales =>
      supportedEntries.map((entry) => entry.locale).toList(growable: false);

  /// Normalizes regional tags (`hi-IN`, `mr_IN`) and falls back to English for unknown codes.
  static SupportedLocaleEntry resolve(String? rawCode) {
    if (rawCode == null || rawCode.trim().isEmpty) {
      return defaultEntry;
    }
    final normalized = rawCode.trim().toLowerCase().split(RegExp(r'[-_]')).first;
    for (final entry in supportedEntries) {
      if (entry.languageCode == normalized) {
        return entry;
      }
    }
    return defaultEntry;
  }
}
