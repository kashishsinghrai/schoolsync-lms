// Design tokens matching the VidyaSetu Stitch design system (light-first palette and 4px grid).

import 'package:material_ui/material_ui.dart';

/// Color, radius, spacing, and typography tokens shared across VidyaSetu mobile screens.
abstract final class VidyaColors {
  static const Color background = Color(0xFFFAFAF9);
  static const Color surface = Color(0xFFFFFFFF);
  static const Color surfaceSubtle = Color(0xFFFAFAF9);

  static const Color textPrimary = Color(0xFF18181B);
  static const Color textSecondary = Color(0xFF6B6B73);

  static const Color primary = Color(0xFF4F46E5);
  static const Color primaryHover = Color(0xFF4338CA);
  static const Color primarySoft = Color(0xFFEEF2FF);
  static const Color onPrimary = Color(0xFFFFFFFF);

  static const Color border = Color(0xFFE7E5E4);
  static const Color borderStrong = Color(0xFFD6D3D1);

  static const Color success = Color(0xFF16A34A);
  static const Color successSoft = Color(0xFFF0FDF4);
  static const Color warning = Color(0xFFD97706);
  static const Color warningSoft = Color(0xFFFFFBEB);
  static const Color error = Color(0xFFDC2626);
  static const Color errorSoft = Color(0xFFFEF2F2);
}

/// Spacing constants on the 4dp/8dp grid matching Stitch gutters.
abstract final class VidyaSpacing {
  static const double xs = 4;
  static const double sm = 8;
  static const double md = 16;
  static const double lg = 24;
  static const double xl = 32;
  static const double section = 40;
  static const double minTouchTarget = 48;
}

/// Border radii for crisp bordered cards, buttons, inputs, and status badges.
abstract final class VidyaRadii {
  static const double sm = 8;
  static const double md = 12;
  static const double lg = 16;
  static const double pill = 9999;
}

/// Font family names declared in pubspec.yaml using self-hosted static TTFs.
abstract final class VidyaTypography {
  static const String primaryFamily = 'PlusJakartaSans';
  static const List<String> fallbackFamilies = ['NotoSansDevanagari'];

  /// Tabular figure feature for counts, dates, roll numbers, and lock countdowns.
  static TextStyle tabular(TextStyle? base) =>
      (base ?? const TextStyle()).copyWith(fontFeatures: const [FontFeature.tabularFigures()]);
}
