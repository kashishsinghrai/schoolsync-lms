// Design tokens matching the VidyaSetu Pan-India Luxury 3D & Platinum system.

import 'package:material_ui/material_ui.dart';

/// Color, radius, spacing, elevation, and typography tokens shared across VidyaSetu mobile screens.
abstract final class VidyaColors {
  static const Color background = Color(0xFFF7F6F2);
  static const Color surface = Color(0xFFFFFFFF);
  static const Color surfaceSubtle = Color(0xFFF3F1EA);
  static const Color surfaceRecessed = Color(0xFFEFECE4);

  static const Color textPrimary = Color(0xFF0F172A);
  static const Color textSecondary = Color(0xFF525866);

  static const Color primary = Color(0xFF2E3A8C);
  static const Color primaryHover = Color(0xFF232D72);
  static const Color primarySoft = Color(0xFFEEF0FA);
  static const Color onPrimary = Color(0xFFFFFFFF);

  static const Color gold = Color(0xFFB4832C);
  static const Color goldSoft = Color(0xFFFDF7EA);
  static const Color goldBorder = Color(0xFFE5CFA0);

  static const Color border = Color(0xFFE6E2D8);
  static const Color borderStrong = Color(0xFFD5CFC1);

  static const Color success = Color(0xFF0D7A5F);
  static const Color successSoft = Color(0xFFECFDF5);
  static const Color warning = Color(0xFFB45309);
  static const Color warningSoft = Color(0xFFFFFBEB);
  static const Color error = Color(0xFFC81E1E);
  static const Color errorSoft = Color(0xFFFEF2F2);

  // Dark brushed titanium surface tokens reserved for the flagship Platinum Student Pass.
  static const Color platinumTop = Color(0xFF0F172A);
  static const Color platinumMid = Color(0xFF1E293B);
  static const Color platinumBottom = Color(0xFF111827);
  static const Color platinumBorder = Color(0x59CBD5E1);
  static const Color platinumGoldText = Color(0xFFF3DBA2);
}

/// Subtle layered shadows creating tactile 3D separation without heavy chrome.
abstract final class VidyaShadows {
  static const List<BoxShadow> cardElevation = [
    BoxShadow(
      color: Color(0x0A0F172A),
      blurRadius: 6,
      offset: Offset(0, 2),
    ),
    BoxShadow(
      color: Color(0x120F172A),
      blurRadius: 24,
      spreadRadius: -8,
      offset: Offset(0, 12),
    ),
  ];

  static const List<BoxShadow> platinumElevation = [
    BoxShadow(
      color: Color(0x660F172A),
      blurRadius: 32,
      spreadRadius: -10,
      offset: Offset(0, 18),
    ),
  ];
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

/// Border radii for beveled porcelain cards, hero passes, buttons, and status badges.
abstract final class VidyaRadii {
  static const double sm = 10;
  static const double md = 14;
  static const double lg = 16;
  static const double hero = 20;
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
