// Translates domain enum values consistently through generated AppLocalizations.

import '../../l10n/app_localizations.dart';
import '../../features/parent/domain/trust_ops_models.dart';
import '../localization/locale_registry.dart';
import '../../shared/models/personal_attendance.dart';

/// Returns localized display label for an attendance mark status.
String localizedAttendanceStatus(AppLocalizations l10n, AttendanceStatus status) {
  return switch (status) {
    AttendanceStatus.present => l10n.statusPresent,
    AttendanceStatus.absent => l10n.statusAbsent,
    AttendanceStatus.late => l10n.statusLate,
    AttendanceStatus.halfDay => l10n.statusHalfDay,
    AttendanceStatus.excused => l10n.statusExcused,
  };
}

/// Returns localized display label for an attendance capture source channel.
String localizedCaptureMode(AppLocalizations l10n, AttendanceCaptureMode mode) {
  return switch (mode) {
    AttendanceCaptureMode.roster => l10n.captureModeRoster,
    AttendanceCaptureMode.cardScan => l10n.captureModeCardScan,
  };
}

/// Returns localized display label for a parental consent type.
String localizedConsentType(AppLocalizations l10n, ConsentType type) {
  return switch (type) {
    ConsentType.dataProcessing => l10n.consentTypeDataProcessing,
    ConsentType.attendanceCard => l10n.consentTypeAttendanceCard,
    ConsentType.communications => l10n.consentTypeCommunications,
  };
}

/// Returns localized display label for a consent status.
String localizedConsentStatus(AppLocalizations l10n, ConsentStatus status) {
  return switch (status) {
    ConsentStatus.granted => l10n.consentStatusGranted,
    ConsentStatus.revoked => l10n.consentStatusWithdrawn,
  };
}

/// Returns localized display label for how a consent record was captured.
String localizedCaptureChannel(AppLocalizations l10n, ConsentCaptureChannel channel) {
  return switch (channel) {
    ConsentCaptureChannel.adminOfflineForm => l10n.captureChannelOffline,
    ConsentCaptureChannel.mobileApp => l10n.captureChannelMobile,
    ConsentCaptureChannel.webPortal => l10n.captureChannelWeb,
  };
}

/// Returns localized parent-child relationship label.
String localizedRelationship(AppLocalizations l10n, String relationshipType) {
  return switch (relationshipType) {
    'MOTHER' => l10n.relationshipMother,
    'FATHER' => l10n.relationshipFather,
    'GUARDIAN' => l10n.relationshipGuardian,
    'LEGAL_GUARDIAN' => l10n.relationshipLegalGuardian,
    'GRANDPARENT' => l10n.relationshipGrandparent,
    _ => l10n.relationshipDefault,
  };
}

/// Returns the Intl locale tag registered for the active Flutter language code.
String intlLocaleTagForLanguage(String languageCode) {
  return LocaleRegistry.resolve(languageCode).intlLocaleTag;
}

String localizedFeeCategory(FeeCategory category) {
  return switch (category) {
    FeeCategory.tuition => 'Tuition',
    FeeCategory.lab => 'Laboratory',
    FeeCategory.bus => 'School Bus',
    FeeCategory.exam => 'Examination',
    FeeCategory.other => 'Other',
  };
}

String localizedPaymentMode(PaymentMode mode) {
  return switch (mode) {
    PaymentMode.cash => 'Cash',
    PaymentMode.upi => 'UPI',
    PaymentMode.card => 'Card',
    PaymentMode.bankTransfer => 'Bank Transfer',
  };
}

String localizedConcernCategory(ConcernCategory category) {
  return switch (category) {
    ConcernCategory.bus => 'Transport',
    ConcernCategory.studies => 'Academics',
    ConcernCategory.fees => 'Fees',
    ConcernCategory.other => 'General',
  };
}

String localizedConcernStatus(ConcernStatus status) {
  return switch (status) {
    ConcernStatus.open => 'Open',
    ConcernStatus.inProgress => 'In progress',
    ConcernStatus.resolved => 'Resolved',
  };
}
