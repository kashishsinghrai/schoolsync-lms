// ignore: unused_import
import 'package:intl/intl.dart' as intl;

import 'app_localizations.dart';

// ignore_for_file: type=lint

/// The translations for English (`en`).
class AppLocalizationsEn extends AppLocalizations {
  AppLocalizationsEn([String locale = 'en']) : super(locale);

  @override
  String get appTitle => 'VidyaSetu';

  @override
  String get brandTagline => 'Trust-Centric School Portal';

  @override
  String get loginTitle => 'Sign in to VidyaSetu';

  @override
  String get loginSubtitle =>
      'Choose your role and enter your school credentials.';

  @override
  String get roleTeacher => 'Teacher';

  @override
  String get roleParent => 'Parent';

  @override
  String get roleStudent => 'Student';

  @override
  String get adminWebRedirectNote =>
      'School or platform administrator? Please sign in on the web portal.';

  @override
  String get schoolCodeLabel => 'School code';

  @override
  String get schoolCodeHint => 'e.g. SUNRISE';

  @override
  String get identifierTypeEmail => 'Email';

  @override
  String get identifierTypePhone => 'Phone';

  @override
  String get emailAddressLabel => 'Email address';

  @override
  String get phoneNumberLabel => 'Phone number';

  @override
  String get phoneNumberHint => 'e.g. +919876543210';

  @override
  String get admissionNumberLabel => 'Admission number';

  @override
  String get studentCardCodeLabel => 'Student card code';

  @override
  String get studentCardPasswordHint =>
      'Your card code identifies your profile and always requires your password.';

  @override
  String get passwordLabel => 'Password';

  @override
  String get confirmPasswordLabel => 'Confirm password';

  @override
  String get signInButton => 'Sign in';

  @override
  String get signingInButton => 'Signing in...';

  @override
  String get activateStudentLink => 'Activate student account';

  @override
  String get acceptInviteLink => 'Have an invite token?';

  @override
  String get forgotPasswordLink => 'Forgot password?';

  @override
  String get redeemAssistedResetLink => 'Have a parent or school reset code?';

  @override
  String get acceptInviteTitle => 'Accept invitation';

  @override
  String get acceptInviteSubtitle =>
      'Use the token sent to your email to activate your account.';

  @override
  String get inviteTokenLabel => 'Invitation token';

  @override
  String get fullNameLabel => 'Full name';

  @override
  String get fullNameTeacherParentHelper =>
      'Required for Teacher and Parent accounts.';

  @override
  String get acceptInviteButton => 'Accept invitation';

  @override
  String get inviteSuccessTitle => 'Account activated';

  @override
  String get inviteSuccessBody =>
      'Your account is active. You can now sign in with your password.';

  @override
  String get activateStudentTitle => 'Activate student account';

  @override
  String get activateStudentSubtitle =>
      'Enter your school code or card code along with the 8-character activation code from your school.';

  @override
  String get activationCodeLabel => 'Activation code';

  @override
  String get activateStudentButton => 'Activate account';

  @override
  String get activationSuccessTitle => 'Student account active';

  @override
  String get activationSuccessBody =>
      'You can now sign in using your admission number or card code and password.';

  @override
  String get forgotPasswordTitle => 'Forgot password';

  @override
  String get forgotPasswordSubtitle =>
      'Request a password reset link sent to your verified school email.';

  @override
  String get sendResetLinkButton => 'Send reset instructions';

  @override
  String get alreadyHaveResetTokenLink => 'Already have an email reset token?';

  @override
  String get studentNoEmailResetHint =>
      'Students without a verified email can ask a parent or school admin for a short reset code.';

  @override
  String get resetPasswordTitle => 'Set a new password';

  @override
  String get resetPasswordSubtitle =>
      'Paste the reset token from your email and choose a strong password.';

  @override
  String get resetTokenLabel => 'Reset token';

  @override
  String get updatePasswordButton => 'Update password';

  @override
  String get redeemResetTitle => 'Redeem student reset code';

  @override
  String get redeemResetSubtitle =>
      'Enter the 8-character code shared by your parent or school office (valid for 2 hours).';

  @override
  String get resetCodeLabel => '8-character reset code';

  @override
  String get backToSignIn => 'Back to sign in';

  @override
  String get accountTabLabel => 'Account';

  @override
  String get homeTabLabel => 'Home';

  @override
  String get todayTabLabel => 'Today';

  @override
  String get attendanceTabLabel => 'Attendance';

  @override
  String get consentsTabLabel => 'Consents';

  @override
  String get wrongPortalTitle => 'Use the Web Portal';

  @override
  String get wrongPortalMessage =>
      'This mobile app is for teachers, parents, and students. Please sign in on the VidyaSetu web portal for school or platform administration.';

  @override
  String get consentLockedTitle => 'Parental Consent Required';

  @override
  String get consentLockedMessage =>
      'Access to student portal features requires active parental data-processing consent. Ask your parent or school office to review consent settings before signing in again.';

  @override
  String get signOutButton => 'Sign out';

  @override
  String get signOutEverywhereButton => 'Sign out from all devices';

  @override
  String get signOutEverywhereConfirmTitle => 'Sign out everywhere?';

  @override
  String get signOutEverywhereConfirmBody =>
      'All active sessions across every device will be closed immediately and will require signing in again.';
}
