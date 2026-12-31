// Light-first Material 3 ThemeData implementing VidyaSetu bordered surfaces and Stitch typography.

import 'package:material_ui/material_ui.dart';

import '../localization/locale_registry.dart';
import 'vidya_tokens.dart';

/// Builds the application ThemeData calibrated for daylight legibility and 48dp touch targets.
ThemeData buildVidyaTheme({SupportedLocaleEntry? localeEntry}) {
  final primaryFont = localeEntry?.primaryFontFamily ?? VidyaTypography.primaryFamily;
  final fallbackFonts = localeEntry?.fallbackFontFamilies ?? VidyaTypography.fallbackFamilies;
  const colorScheme = ColorScheme(
    brightness: Brightness.light,
    primary: VidyaColors.primary,
    onPrimary: VidyaColors.onPrimary,
    primaryContainer: VidyaColors.primarySoft,
    onPrimaryContainer: VidyaColors.primary,
    secondary: VidyaColors.textSecondary,
    onSecondary: VidyaColors.onPrimary,
    secondaryContainer: VidyaColors.primarySoft,
    onSecondaryContainer: VidyaColors.textPrimary,
    error: VidyaColors.error,
    onError: VidyaColors.onPrimary,
    errorContainer: VidyaColors.errorSoft,
    onErrorContainer: VidyaColors.textPrimary,
    surface: VidyaColors.surface,
    onSurface: VidyaColors.textPrimary,
    onSurfaceVariant: VidyaColors.textSecondary,
    outline: VidyaColors.textSecondary,
    outlineVariant: VidyaColors.border,
    surfaceContainerLowest: VidyaColors.surface,
    surfaceContainerLow: VidyaColors.background,
    surfaceContainer: VidyaColors.background,
    surfaceContainerHigh: VidyaColors.border,
    surfaceContainerHighest: VidyaColors.borderStrong,
  );

  TextStyle typeStyle(
    double size,
    double heightPx,
    FontWeight weight, {
    double letterSpacing = 0,
    Color color = VidyaColors.textPrimary,
  }) {
    return TextStyle(
      fontFamily: primaryFont,
      fontFamilyFallback: fallbackFonts,
      fontSize: size,
      height: heightPx / size,
      fontWeight: weight,
      letterSpacing: letterSpacing,
      color: color,
    );
  }

  final textTheme = TextTheme(
    displaySmall: typeStyle(32, 40, FontWeight.w700, letterSpacing: -0.5),
    headlineLarge: typeStyle(30, 38, FontWeight.w700, letterSpacing: -0.5),
    headlineMedium: typeStyle(24, 32, FontWeight.w600, letterSpacing: -0.25),
    titleLarge: typeStyle(18, 26, FontWeight.w600, letterSpacing: -0.1),
    titleMedium: typeStyle(16, 24, FontWeight.w600),
    bodyLarge: typeStyle(17, 26, FontWeight.w400),
    bodyMedium: typeStyle(16, 24, FontWeight.w400),
    bodySmall: typeStyle(14, 20, FontWeight.w400, color: VidyaColors.textSecondary),
    labelLarge: typeStyle(15, 20, FontWeight.w600),
    labelMedium: typeStyle(14, 20, FontWeight.w600),
    labelSmall: typeStyle(13, 18, FontWeight.w500, color: VidyaColors.textSecondary),
  );

  final inputBorder = OutlineInputBorder(
    borderRadius: BorderRadius.circular(VidyaRadii.md),
    borderSide: const BorderSide(color: VidyaColors.border),
  );

  return ThemeData(
    useMaterial3: true,
    colorScheme: colorScheme,
    scaffoldBackgroundColor: VidyaColors.background,
    fontFamily: primaryFont,
    textTheme: textTheme,
    appBarTheme: AppBarTheme(
      backgroundColor: VidyaColors.surface,
      foregroundColor: VidyaColors.textPrimary,
      elevation: 0,
      scrolledUnderElevation: 0,
      surfaceTintColor: Colors.transparent,
      titleTextStyle: textTheme.titleLarge,
      shape: const Border(
        bottom: BorderSide(color: VidyaColors.border),
      ),
    ),
    cardTheme: CardThemeData(
      color: VidyaColors.surface,
      elevation: 0,
      margin: EdgeInsets.zero,
      surfaceTintColor: Colors.transparent,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(VidyaRadii.lg),
        side: const BorderSide(color: VidyaColors.border),
      ),
    ),
    inputDecorationTheme: InputDecorationTheme(
      filled: true,
      fillColor: VidyaColors.surface,
      contentPadding: const EdgeInsets.symmetric(
        horizontal: VidyaSpacing.md,
        vertical: 14,
      ),
      border: inputBorder,
      enabledBorder: inputBorder,
      focusedBorder: OutlineInputBorder(
        borderRadius: BorderRadius.circular(VidyaRadii.md),
        borderSide: const BorderSide(color: VidyaColors.primary, width: 1.5),
      ),
      errorBorder: OutlineInputBorder(
        borderRadius: BorderRadius.circular(VidyaRadii.md),
        borderSide: const BorderSide(color: VidyaColors.error, width: 1.5),
      ),
      focusedErrorBorder: OutlineInputBorder(
        borderRadius: BorderRadius.circular(VidyaRadii.md),
        borderSide: const BorderSide(color: VidyaColors.error, width: 1.5),
      ),
      hintStyle: textTheme.bodyMedium?.copyWith(color: VidyaColors.textSecondary),
      labelStyle: textTheme.labelMedium?.copyWith(color: VidyaColors.textPrimary),
      errorMaxLines: 3,
    ),
    filledButtonTheme: FilledButtonThemeData(
      style: FilledButton.styleFrom(
        backgroundColor: VidyaColors.primary,
        foregroundColor: VidyaColors.onPrimary,
        minimumSize: const Size.fromHeight(VidyaSpacing.minTouchTarget),
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(VidyaRadii.md),
        ),
        textStyle: textTheme.labelLarge,
        elevation: 0,
      ),
    ),
    outlinedButtonTheme: OutlinedButtonThemeData(
      style: OutlinedButton.styleFrom(
        foregroundColor: VidyaColors.primary,
        backgroundColor: VidyaColors.surface,
        minimumSize: const Size(0, VidyaSpacing.minTouchTarget),
        side: const BorderSide(color: VidyaColors.border),
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(VidyaRadii.md),
        ),
        textStyle: textTheme.labelLarge,
      ),
    ),
    textButtonTheme: TextButtonThemeData(
      style: TextButton.styleFrom(
        foregroundColor: VidyaColors.primary,
        minimumSize: const Size(0, 44),
        textStyle: textTheme.labelMedium,
      ),
    ),
    navigationBarTheme: NavigationBarThemeData(
      backgroundColor: VidyaColors.surface,
      surfaceTintColor: Colors.transparent,
      indicatorColor: VidyaColors.primarySoft,
      elevation: 2,
      shadowColor: const Color(0x140F172A),
      height: 68,
      labelTextStyle: WidgetStateProperty.resolveWith((states) {
        final selected = states.contains(WidgetState.selected);
        return textTheme.labelSmall?.copyWith(
          color: selected ? VidyaColors.primary : VidyaColors.textSecondary,
          fontWeight: selected ? FontWeight.w600 : FontWeight.w500,
        );
      }),
    ),
    dividerTheme: const DividerThemeData(
      color: VidyaColors.border,
      thickness: 1,
      space: 1,
    ),
  );
}
