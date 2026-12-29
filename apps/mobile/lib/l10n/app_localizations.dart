import 'dart:async';

import 'package:flutter/foundation.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:intl/intl.dart' as intl;

import 'app_localizations_en.dart';

// ignore_for_file: type=lint

/// Callers can lookup localized strings with an instance of AppLocalizations
/// returned by `AppLocalizations.of(context)`.
///
/// Applications need to include `AppLocalizations.delegate()` in their app's
/// `localizationDelegates` list, and the locales they support in the app's
/// `supportedLocales` list. For example:
///
/// ```dart
/// import 'l10n/app_localizations.dart';
///
/// return MaterialApp(
///   localizationsDelegates: AppLocalizations.localizationsDelegates,
///   supportedLocales: AppLocalizations.supportedLocales,
///   home: MyApplicationHome(),
/// );
/// ```
///
/// ## Update pubspec.yaml
///
/// Please make sure to update your pubspec.yaml to include the following
/// packages:
///
/// ```yaml
/// dependencies:
///   # Internationalization support.
///   flutter_localizations:
///     sdk: flutter
///   intl: any # Use the pinned version from flutter_localizations
///
///   # Rest of dependencies
/// ```
///
/// ## iOS Applications
///
/// iOS applications define key application metadata, including supported
/// locales, in an Info.plist file that is built into the application bundle.
/// To configure the locales supported by your app, you’ll need to edit this
/// file.
///
/// First, open your project’s ios/Runner.xcworkspace Xcode workspace file.
/// Then, in the Project Navigator, open the Info.plist file under the Runner
/// project’s Runner folder.
///
/// Next, select the Information Property List item, select Add Item from the
/// Editor menu, then select Localizations from the pop-up menu.
///
/// Select and expand the newly-created Localizations item then, for each
/// locale your application supports, add a new item and select the locale
/// you wish to add from the pop-up menu in the Value field. This list should
/// be consistent with the languages listed in the AppLocalizations.supportedLocales
/// property.
abstract class AppLocalizations {
  AppLocalizations(String locale)
    : localeName = intl.Intl.canonicalizedLocale(locale.toString());

  final String localeName;

  static AppLocalizations of(BuildContext context) {
    return Localizations.of<AppLocalizations>(context, AppLocalizations)!;
  }

  static const LocalizationsDelegate<AppLocalizations> delegate =
      _AppLocalizationsDelegate();

  /// A list of this localizations delegate along with the default localizations
  /// delegates.
  ///
  /// Returns a list of localizations delegates containing this delegate along with
  /// GlobalMaterialLocalizations.delegate, GlobalCupertinoLocalizations.delegate,
  /// and GlobalWidgetsLocalizations.delegate.
  ///
  /// Additional delegates can be added by appending to this list in
  /// MaterialApp. This list does not have to be used at all if a custom list
  /// of delegates is preferred or required.
  static const List<LocalizationsDelegate<dynamic>> localizationsDelegates =
      <LocalizationsDelegate<dynamic>>[
        delegate,
        GlobalMaterialLocalizations.delegate,
        GlobalCupertinoLocalizations.delegate,
        GlobalWidgetsLocalizations.delegate,
      ];

  /// A list of this localizations delegate's supported locales.
  static const List<Locale> supportedLocales = <Locale>[Locale('en')];

  /// No description provided for @appTitle.
  ///
  /// In en, this message translates to:
  /// **'VidyaSetu'**
  String get appTitle;

  /// No description provided for @brandTagline.
  ///
  /// In en, this message translates to:
  /// **'Trust-Centric School Portal'**
  String get brandTagline;

  /// No description provided for @loginTitle.
  ///
  /// In en, this message translates to:
  /// **'Sign in to VidyaSetu'**
  String get loginTitle;

  /// No description provided for @loginSubtitle.
  ///
  /// In en, this message translates to:
  /// **'Choose your role and enter your school credentials.'**
  String get loginSubtitle;

  /// No description provided for @roleTeacher.
  ///
  /// In en, this message translates to:
  /// **'Teacher'**
  String get roleTeacher;

  /// No description provided for @roleParent.
  ///
  /// In en, this message translates to:
  /// **'Parent'**
  String get roleParent;

  /// No description provided for @roleStudent.
  ///
  /// In en, this message translates to:
  /// **'Student'**
  String get roleStudent;

  /// No description provided for @adminWebRedirectNote.
  ///
  /// In en, this message translates to:
  /// **'School or platform administrator? Please sign in on the web portal.'**
  String get adminWebRedirectNote;

  /// No description provided for @schoolCodeLabel.
  ///
  /// In en, this message translates to:
  /// **'School code'**
  String get schoolCodeLabel;

  /// No description provided for @schoolCodeHint.
  ///
  /// In en, this message translates to:
  /// **'e.g. SUNRISE'**
  String get schoolCodeHint;

  /// No description provided for @identifierTypeEmail.
  ///
  /// In en, this message translates to:
  /// **'Email'**
  String get identifierTypeEmail;

  /// No description provided for @identifierTypePhone.
  ///
  /// In en, this message translates to:
  /// **'Phone'**
  String get identifierTypePhone;

  /// No description provided for @emailAddressLabel.
  ///
  /// In en, this message translates to:
  /// **'Email address'**
  String get emailAddressLabel;

  /// No description provided for @phoneNumberLabel.
  ///
  /// In en, this message translates to:
  /// **'Phone number'**
  String get phoneNumberLabel;

  /// No description provided for @phoneNumberHint.
  ///
  /// In en, this message translates to:
  /// **'e.g. +919876543210'**
  String get phoneNumberHint;

  /// No description provided for @admissionNumberLabel.
  ///
  /// In en, this message translates to:
  /// **'Admission number'**
  String get admissionNumberLabel;

  /// No description provided for @studentCardCodeLabel.
  ///
  /// In en, this message translates to:
  /// **'Student card code'**
  String get studentCardCodeLabel;

  /// No description provided for @studentCardPasswordHint.
  ///
  /// In en, this message translates to:
  /// **'Your card code identifies your profile and always requires your password.'**
  String get studentCardPasswordHint;

  /// No description provided for @passwordLabel.
  ///
  /// In en, this message translates to:
  /// **'Password'**
  String get passwordLabel;

  /// No description provided for @confirmPasswordLabel.
  ///
  /// In en, this message translates to:
  /// **'Confirm password'**
  String get confirmPasswordLabel;

  /// No description provided for @signInButton.
  ///
  /// In en, this message translates to:
  /// **'Sign in'**
  String get signInButton;

  /// No description provided for @signingInButton.
  ///
  /// In en, this message translates to:
  /// **'Signing in...'**
  String get signingInButton;

  /// No description provided for @activateStudentLink.
  ///
  /// In en, this message translates to:
  /// **'Activate student account'**
  String get activateStudentLink;

  /// No description provided for @acceptInviteLink.
  ///
  /// In en, this message translates to:
  /// **'Have an invite token?'**
  String get acceptInviteLink;

  /// No description provided for @forgotPasswordLink.
  ///
  /// In en, this message translates to:
  /// **'Forgot password?'**
  String get forgotPasswordLink;

  /// No description provided for @redeemAssistedResetLink.
  ///
  /// In en, this message translates to:
  /// **'Have a parent or school reset code?'**
  String get redeemAssistedResetLink;

  /// No description provided for @acceptInviteTitle.
  ///
  /// In en, this message translates to:
  /// **'Accept invitation'**
  String get acceptInviteTitle;

  /// No description provided for @acceptInviteSubtitle.
  ///
  /// In en, this message translates to:
  /// **'Use the token sent to your email to activate your account.'**
  String get acceptInviteSubtitle;

  /// No description provided for @inviteTokenLabel.
  ///
  /// In en, this message translates to:
  /// **'Invitation token'**
  String get inviteTokenLabel;

  /// No description provided for @fullNameLabel.
  ///
  /// In en, this message translates to:
  /// **'Full name'**
  String get fullNameLabel;

  /// No description provided for @fullNameTeacherParentHelper.
  ///
  /// In en, this message translates to:
  /// **'Required for Teacher and Parent accounts.'**
  String get fullNameTeacherParentHelper;

  /// No description provided for @acceptInviteButton.
  ///
  /// In en, this message translates to:
  /// **'Accept invitation'**
  String get acceptInviteButton;

  /// No description provided for @inviteSuccessTitle.
  ///
  /// In en, this message translates to:
  /// **'Account activated'**
  String get inviteSuccessTitle;

  /// No description provided for @inviteSuccessBody.
  ///
  /// In en, this message translates to:
  /// **'Your account is active. You can now sign in with your password.'**
  String get inviteSuccessBody;

  /// No description provided for @activateStudentTitle.
  ///
  /// In en, this message translates to:
  /// **'Activate student account'**
  String get activateStudentTitle;

  /// No description provided for @activateStudentSubtitle.
  ///
  /// In en, this message translates to:
  /// **'Enter your school code or card code along with the 8-character activation code from your school.'**
  String get activateStudentSubtitle;

  /// No description provided for @activationCodeLabel.
  ///
  /// In en, this message translates to:
  /// **'Activation code'**
  String get activationCodeLabel;

  /// No description provided for @activateStudentButton.
  ///
  /// In en, this message translates to:
  /// **'Activate account'**
  String get activateStudentButton;

  /// No description provided for @activationSuccessTitle.
  ///
  /// In en, this message translates to:
  /// **'Student account active'**
  String get activationSuccessTitle;

  /// No description provided for @activationSuccessBody.
  ///
  /// In en, this message translates to:
  /// **'You can now sign in using your admission number or card code and password.'**
  String get activationSuccessBody;

  /// No description provided for @forgotPasswordTitle.
  ///
  /// In en, this message translates to:
  /// **'Forgot password'**
  String get forgotPasswordTitle;

  /// No description provided for @forgotPasswordSubtitle.
  ///
  /// In en, this message translates to:
  /// **'Request a password reset link sent to your verified school email.'**
  String get forgotPasswordSubtitle;

  /// No description provided for @sendResetLinkButton.
  ///
  /// In en, this message translates to:
  /// **'Send reset instructions'**
  String get sendResetLinkButton;

  /// No description provided for @alreadyHaveResetTokenLink.
  ///
  /// In en, this message translates to:
  /// **'Already have an email reset token?'**
  String get alreadyHaveResetTokenLink;

  /// No description provided for @studentNoEmailResetHint.
  ///
  /// In en, this message translates to:
  /// **'Students without a verified email can ask a parent or school admin for a short reset code.'**
  String get studentNoEmailResetHint;

  /// No description provided for @resetPasswordTitle.
  ///
  /// In en, this message translates to:
  /// **'Set a new password'**
  String get resetPasswordTitle;

  /// No description provided for @resetPasswordSubtitle.
  ///
  /// In en, this message translates to:
  /// **'Paste the reset token from your email and choose a strong password.'**
  String get resetPasswordSubtitle;

  /// No description provided for @resetTokenLabel.
  ///
  /// In en, this message translates to:
  /// **'Reset token'**
  String get resetTokenLabel;

  /// No description provided for @updatePasswordButton.
  ///
  /// In en, this message translates to:
  /// **'Update password'**
  String get updatePasswordButton;

  /// No description provided for @redeemResetTitle.
  ///
  /// In en, this message translates to:
  /// **'Redeem student reset code'**
  String get redeemResetTitle;

  /// No description provided for @redeemResetSubtitle.
  ///
  /// In en, this message translates to:
  /// **'Enter the 8-character code shared by your parent or school office (valid for 2 hours).'**
  String get redeemResetSubtitle;

  /// No description provided for @resetCodeLabel.
  ///
  /// In en, this message translates to:
  /// **'8-character reset code'**
  String get resetCodeLabel;

  /// No description provided for @backToSignIn.
  ///
  /// In en, this message translates to:
  /// **'Back to sign in'**
  String get backToSignIn;

  /// No description provided for @accountTabLabel.
  ///
  /// In en, this message translates to:
  /// **'Account'**
  String get accountTabLabel;

  /// No description provided for @homeTabLabel.
  ///
  /// In en, this message translates to:
  /// **'Home'**
  String get homeTabLabel;

  /// No description provided for @todayTabLabel.
  ///
  /// In en, this message translates to:
  /// **'Today'**
  String get todayTabLabel;

  /// No description provided for @attendanceTabLabel.
  ///
  /// In en, this message translates to:
  /// **'Attendance'**
  String get attendanceTabLabel;

  /// No description provided for @consentsTabLabel.
  ///
  /// In en, this message translates to:
  /// **'Consents'**
  String get consentsTabLabel;

  /// No description provided for @wrongPortalTitle.
  ///
  /// In en, this message translates to:
  /// **'Use the Web Portal'**
  String get wrongPortalTitle;

  /// No description provided for @wrongPortalMessage.
  ///
  /// In en, this message translates to:
  /// **'This mobile app is for teachers, parents, and students. Please sign in on the VidyaSetu web portal for school or platform administration.'**
  String get wrongPortalMessage;

  /// No description provided for @consentLockedTitle.
  ///
  /// In en, this message translates to:
  /// **'Parental Consent Required'**
  String get consentLockedTitle;

  /// No description provided for @consentLockedMessage.
  ///
  /// In en, this message translates to:
  /// **'Access to student portal features requires active parental data-processing consent. Ask your parent or school office to review consent settings before signing in again.'**
  String get consentLockedMessage;

  /// No description provided for @signOutButton.
  ///
  /// In en, this message translates to:
  /// **'Sign out'**
  String get signOutButton;

  /// No description provided for @signOutEverywhereButton.
  ///
  /// In en, this message translates to:
  /// **'Sign out from all devices'**
  String get signOutEverywhereButton;

  /// No description provided for @signOutEverywhereConfirmTitle.
  ///
  /// In en, this message translates to:
  /// **'Sign out everywhere?'**
  String get signOutEverywhereConfirmTitle;

  /// No description provided for @signOutEverywhereConfirmBody.
  ///
  /// In en, this message translates to:
  /// **'All active sessions across every device will be closed immediately and will require signing in again.'**
  String get signOutEverywhereConfirmBody;
}

class _AppLocalizationsDelegate
    extends LocalizationsDelegate<AppLocalizations> {
  const _AppLocalizationsDelegate();

  @override
  Future<AppLocalizations> load(Locale locale) {
    return SynchronousFuture<AppLocalizations>(lookupAppLocalizations(locale));
  }

  @override
  bool isSupported(Locale locale) =>
      <String>['en'].contains(locale.languageCode);

  @override
  bool shouldReload(_AppLocalizationsDelegate old) => false;
}

AppLocalizations lookupAppLocalizations(Locale locale) {
  // Lookup logic when only language code is specified.
  switch (locale.languageCode) {
    case 'en':
      return AppLocalizationsEn();
  }

  throw FlutterError(
    'AppLocalizations.delegate failed to load unsupported locale "$locale". This is likely '
    'an issue with the localizations generation tool. Please file an issue '
    'on GitHub with a reproducible sample app and the gen-l10n configuration '
    'that was used.',
  );
}
