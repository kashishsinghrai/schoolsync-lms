import 'dart:async';

import 'package:flutter/foundation.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:intl/intl.dart' as intl;

import 'app_localizations_en.dart';
import 'app_localizations_hi.dart';
import 'app_localizations_mr.dart';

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
  static const List<Locale> supportedLocales = <Locale>[
    Locale('en'),
    Locale('hi'),
    Locale('mr'),
  ];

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

  /// No description provided for @roleLabel.
  ///
  /// In en, this message translates to:
  /// **'Role'**
  String get roleLabel;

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

  /// No description provided for @sessionNoticeTitle.
  ///
  /// In en, this message translates to:
  /// **'Session notice'**
  String get sessionNoticeTitle;

  /// No description provided for @signInFailedTitle.
  ///
  /// In en, this message translates to:
  /// **'Sign in failed'**
  String get signInFailedTitle;

  /// No description provided for @signInConnectionError.
  ///
  /// In en, this message translates to:
  /// **'Could not reach the sign-in service. Check your connection and try again.'**
  String get signInConnectionError;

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

  /// No description provided for @cancelButton.
  ///
  /// In en, this message translates to:
  /// **'Cancel'**
  String get cancelButton;

  /// No description provided for @retryButton.
  ///
  /// In en, this message translates to:
  /// **'Retry'**
  String get retryButton;

  /// No description provided for @languageLabel.
  ///
  /// In en, this message translates to:
  /// **'Language'**
  String get languageLabel;

  /// No description provided for @languageHint.
  ///
  /// In en, this message translates to:
  /// **'Choose your preferred display language.'**
  String get languageHint;

  /// No description provided for @schoolDetailLabel.
  ///
  /// In en, this message translates to:
  /// **'School'**
  String get schoolDetailLabel;

  /// No description provided for @emailDetailLabel.
  ///
  /// In en, this message translates to:
  /// **'Email'**
  String get emailDetailLabel;

  /// No description provided for @phoneDetailLabel.
  ///
  /// In en, this message translates to:
  /// **'Phone'**
  String get phoneDetailLabel;

  /// No description provided for @admissionNumberDetailLabel.
  ///
  /// In en, this message translates to:
  /// **'Admission Number'**
  String get admissionNumberDetailLabel;

  /// No description provided for @cardCodeDetailLabel.
  ///
  /// In en, this message translates to:
  /// **'Card Code'**
  String get cardCodeDetailLabel;

  /// No description provided for @userRoleFallback.
  ///
  /// In en, this message translates to:
  /// **'User'**
  String get userRoleFallback;

  /// No description provided for @helloGreeting.
  ///
  /// In en, this message translates to:
  /// **'Hello, {name}'**
  String helloGreeting(String name);

  /// No description provided for @welcomeStudentGreeting.
  ///
  /// In en, this message translates to:
  /// **'Welcome, {name}'**
  String welcomeStudentGreeting(String name);

  /// No description provided for @familyPortalForSchool.
  ///
  /// In en, this message translates to:
  /// **'{school} · Family portal'**
  String familyPortalForSchool(String school);

  /// No description provided for @familyPortalFallback.
  ///
  /// In en, this message translates to:
  /// **'Family attendance and consent portal'**
  String get familyPortalFallback;

  /// No description provided for @studentPortalForSchool.
  ///
  /// In en, this message translates to:
  /// **'{school} · Student portal'**
  String studentPortalForSchool(String school);

  /// No description provided for @studentPortalFallback.
  ///
  /// In en, this message translates to:
  /// **'Student attendance portal'**
  String get studentPortalFallback;

  /// No description provided for @switchChildLabel.
  ///
  /// In en, this message translates to:
  /// **'Switch child ({count})'**
  String switchChildLabel(int count);

  /// No description provided for @gradeWithLevel.
  ///
  /// In en, this message translates to:
  /// **'Grade {level}'**
  String gradeWithLevel(int level);

  /// No description provided for @relationshipMother.
  ///
  /// In en, this message translates to:
  /// **'Mother'**
  String get relationshipMother;

  /// No description provided for @relationshipFather.
  ///
  /// In en, this message translates to:
  /// **'Father'**
  String get relationshipFather;

  /// No description provided for @relationshipGuardian.
  ///
  /// In en, this message translates to:
  /// **'Guardian'**
  String get relationshipGuardian;

  /// No description provided for @relationshipLegalGuardian.
  ///
  /// In en, this message translates to:
  /// **'Legal guardian'**
  String get relationshipLegalGuardian;

  /// No description provided for @relationshipGrandparent.
  ///
  /// In en, this message translates to:
  /// **'Grandparent'**
  String get relationshipGrandparent;

  /// No description provided for @relationshipDefault.
  ///
  /// In en, this message translates to:
  /// **'Parent / Guardian'**
  String get relationshipDefault;

  /// No description provided for @loadChildrenErrorTitle.
  ///
  /// In en, this message translates to:
  /// **'Could not load linked children'**
  String get loadChildrenErrorTitle;

  /// No description provided for @noLinkedChildrenTitle.
  ///
  /// In en, this message translates to:
  /// **'No linked children yet'**
  String get noLinkedChildrenTitle;

  /// No description provided for @noLinkedChildrenBody.
  ///
  /// In en, this message translates to:
  /// **'Ask your school office to link your child to this parent account.'**
  String get noLinkedChildrenBody;

  /// No description provided for @studentPortalPausedTitle.
  ///
  /// In en, this message translates to:
  /// **'Student portal access is paused'**
  String get studentPortalPausedTitle;

  /// No description provided for @studentPortalPausedBody.
  ///
  /// In en, this message translates to:
  /// **'Data processing consent is missing or withdrawn. Attendance history stays visible here, while student activation and ID card scans are paused.'**
  String get studentPortalPausedBody;

  /// No description provided for @cardScanPausedTitle.
  ///
  /// In en, this message translates to:
  /// **'ID card scan consent is paused'**
  String get cardScanPausedTitle;

  /// No description provided for @cardScanPausedBody.
  ///
  /// In en, this message translates to:
  /// **'ID card attendance scan consent is paused. Classroom roster marking remains available.'**
  String get cardScanPausedBody;

  /// No description provided for @reviewConsentsButton.
  ///
  /// In en, this message translates to:
  /// **'Review consents'**
  String get reviewConsentsButton;

  /// No description provided for @attendanceOverviewTitle.
  ///
  /// In en, this message translates to:
  /// **'Attendance overview'**
  String get attendanceOverviewTitle;

  /// No description provided for @fullHistoryButton.
  ///
  /// In en, this message translates to:
  /// **'Full history'**
  String get fullHistoryButton;

  /// No description provided for @attendanceUnavailableTitle.
  ///
  /// In en, this message translates to:
  /// **'Attendance unavailable'**
  String get attendanceUnavailableTitle;

  /// No description provided for @latestAttendanceLabel.
  ///
  /// In en, this message translates to:
  /// **'Latest: {date}'**
  String latestAttendanceLabel(String date);

  /// No description provided for @noDailyRecordsInWindow.
  ///
  /// In en, this message translates to:
  /// **'No daily records found in the current window.'**
  String get noDailyRecordsInWindow;

  /// No description provided for @studentRecordSafetyTitle.
  ///
  /// In en, this message translates to:
  /// **'Student record & safety'**
  String get studentRecordSafetyTitle;

  /// No description provided for @studentAccountLabel.
  ///
  /// In en, this message translates to:
  /// **'Student account'**
  String get studentAccountLabel;

  /// No description provided for @studentActivatedLabel.
  ///
  /// In en, this message translates to:
  /// **'Activated'**
  String get studentActivatedLabel;

  /// No description provided for @studentWaitingActivationLabel.
  ///
  /// In en, this message translates to:
  /// **'Waiting for student activation'**
  String get studentWaitingActivationLabel;

  /// No description provided for @manageConsentsResetButton.
  ///
  /// In en, this message translates to:
  /// **'Manage consents & password reset'**
  String get manageConsentsResetButton;

  /// No description provided for @childAttendanceTitle.
  ///
  /// In en, this message translates to:
  /// **'Child Attendance'**
  String get childAttendanceTitle;

  /// No description provided for @childAttendanceSubtitle.
  ///
  /// In en, this message translates to:
  /// **'Daily attendance history (up to 93 days per range)'**
  String get childAttendanceSubtitle;

  /// No description provided for @dpWithdrawnBannerTitle.
  ///
  /// In en, this message translates to:
  /// **'Data processing consent withdrawn'**
  String get dpWithdrawnBannerTitle;

  /// No description provided for @dpWithdrawnBannerBody.
  ///
  /// In en, this message translates to:
  /// **'Existing attendance records remain visible to linked parents for accountability, while student activation and ID card scans stay paused.'**
  String get dpWithdrawnBannerBody;

  /// No description provided for @unableToUpdateAttendanceTitle.
  ///
  /// In en, this message translates to:
  /// **'Unable to update attendance view'**
  String get unableToUpdateAttendanceTitle;

  /// No description provided for @noLinkedChildAttendanceHint.
  ///
  /// In en, this message translates to:
  /// **'No actively linked children are available for attendance lookup.'**
  String get noLinkedChildAttendanceHint;

  /// No description provided for @noAttendanceDaysTitle.
  ///
  /// In en, this message translates to:
  /// **'No attendance days in this range'**
  String get noAttendanceDaysTitle;

  /// No description provided for @noAttendanceDaysParentHint.
  ///
  /// In en, this message translates to:
  /// **'Days without recorded marks appear as Not marked once classes take attendance.'**
  String get noAttendanceDaysParentHint;

  /// No description provided for @loadOlderDaysButton.
  ///
  /// In en, this message translates to:
  /// **'Load older days'**
  String get loadOlderDaysButton;

  /// No description provided for @attendanceSummaryTitle.
  ///
  /// In en, this message translates to:
  /// **'Attendance summary'**
  String get attendanceSummaryTitle;

  /// No description provided for @daysCountLabel.
  ///
  /// In en, this message translates to:
  /// **'{count} days'**
  String daysCountLabel(int count);

  /// No description provided for @statusPresent.
  ///
  /// In en, this message translates to:
  /// **'Present'**
  String get statusPresent;

  /// No description provided for @statusAbsent.
  ///
  /// In en, this message translates to:
  /// **'Absent'**
  String get statusAbsent;

  /// No description provided for @statusLate.
  ///
  /// In en, this message translates to:
  /// **'Late'**
  String get statusLate;

  /// No description provided for @statusHalfDay.
  ///
  /// In en, this message translates to:
  /// **'Half day'**
  String get statusHalfDay;

  /// No description provided for @statusExcused.
  ///
  /// In en, this message translates to:
  /// **'Excused'**
  String get statusExcused;

  /// No description provided for @statusNotMarked.
  ///
  /// In en, this message translates to:
  /// **'Not marked'**
  String get statusNotMarked;

  /// No description provided for @consentPendingBadge.
  ///
  /// In en, this message translates to:
  /// **'Consent pending'**
  String get consentPendingBadge;

  /// No description provided for @thisMonthFilter.
  ///
  /// In en, this message translates to:
  /// **'This month'**
  String get thisMonthFilter;

  /// No description provided for @last7DaysFilter.
  ///
  /// In en, this message translates to:
  /// **'Last 7 days'**
  String get last7DaysFilter;

  /// No description provided for @last30DaysFilter.
  ///
  /// In en, this message translates to:
  /// **'Last 30 days'**
  String get last30DaysFilter;

  /// No description provided for @last90DaysFilter.
  ///
  /// In en, this message translates to:
  /// **'Last 90 days'**
  String get last90DaysFilter;

  /// No description provided for @customFilterButton.
  ///
  /// In en, this message translates to:
  /// **'Custom'**
  String get customFilterButton;

  /// No description provided for @dateRangeHelpText.
  ///
  /// In en, this message translates to:
  /// **'Select up to {days} days'**
  String dateRangeHelpText(int days);

  /// No description provided for @classSectionAcademicSubtitle.
  ///
  /// In en, this message translates to:
  /// **'{className} · Section {sectionName} ({yearName})'**
  String classSectionAcademicSubtitle(
    String className,
    String sectionName,
    String yearName,
  );

  /// No description provided for @captureModeRoster.
  ///
  /// In en, this message translates to:
  /// **'Roster'**
  String get captureModeRoster;

  /// No description provided for @captureModeCardScan.
  ///
  /// In en, this message translates to:
  /// **'Card Scan'**
  String get captureModeCardScan;

  /// No description provided for @editedAtLabel.
  ///
  /// In en, this message translates to:
  /// **'Edited {time}'**
  String editedAtLabel(String time);

  /// No description provided for @editedPlainLabel.
  ///
  /// In en, this message translates to:
  /// **'Edited'**
  String get editedPlainLabel;

  /// No description provided for @consentsAccessTitle.
  ///
  /// In en, this message translates to:
  /// **'Consents & Access'**
  String get consentsAccessTitle;

  /// No description provided for @consentsAccessSubtitle.
  ///
  /// In en, this message translates to:
  /// **'Manage permissions and one-time student password resets'**
  String get consentsAccessSubtitle;

  /// No description provided for @consentUpdatedTitle.
  ///
  /// In en, this message translates to:
  /// **'Consent updated'**
  String get consentUpdatedTitle;

  /// No description provided for @consentUpdateFailedTitle.
  ///
  /// In en, this message translates to:
  /// **'Consent update failed'**
  String get consentUpdateFailedTitle;

  /// No description provided for @noLinkedChildConsentsHint.
  ///
  /// In en, this message translates to:
  /// **'No actively linked children are available for consent management.'**
  String get noLinkedChildConsentsHint;

  /// No description provided for @parentalRevocationBannerTitle.
  ///
  /// In en, this message translates to:
  /// **'Parental revocation stays protected'**
  String get parentalRevocationBannerTitle;

  /// No description provided for @parentalRevocationBannerBody.
  ///
  /// In en, this message translates to:
  /// **'If any active parent personally withdraws consent, access stays paused until that parent grants it again. Paper forms at the school office cannot override a personal withdrawal.'**
  String get parentalRevocationBannerBody;

  /// No description provided for @consentTypeDataProcessing.
  ///
  /// In en, this message translates to:
  /// **'Portal and Record Processing'**
  String get consentTypeDataProcessing;

  /// No description provided for @consentTypeDataProcessingDesc.
  ///
  /// In en, this message translates to:
  /// **'Required for student portal activation and ongoing student sign-in.'**
  String get consentTypeDataProcessingDesc;

  /// No description provided for @consentTypeAttendanceCard.
  ///
  /// In en, this message translates to:
  /// **'ID Card Attendance Scan'**
  String get consentTypeAttendanceCard;

  /// No description provided for @consentTypeAttendanceCardDesc.
  ///
  /// In en, this message translates to:
  /// **'Allows teachers to scan your child card code at school gates. Requires portal processing consent as well.'**
  String get consentTypeAttendanceCardDesc;

  /// No description provided for @consentTypeCommunications.
  ///
  /// In en, this message translates to:
  /// **'School Communications'**
  String get consentTypeCommunications;

  /// No description provided for @consentTypeCommunicationsDesc.
  ///
  /// In en, this message translates to:
  /// **'Optional notices and attendance messages from the school.'**
  String get consentTypeCommunicationsDesc;

  /// No description provided for @consentStatusGranted.
  ///
  /// In en, this message translates to:
  /// **'Granted'**
  String get consentStatusGranted;

  /// No description provided for @consentStatusWithdrawn.
  ///
  /// In en, this message translates to:
  /// **'Withdrawn'**
  String get consentStatusWithdrawn;

  /// No description provided for @consentStatusPending.
  ///
  /// In en, this message translates to:
  /// **'Pending'**
  String get consentStatusPending;

  /// No description provided for @withdrawButton.
  ///
  /// In en, this message translates to:
  /// **'Withdraw'**
  String get withdrawButton;

  /// No description provided for @grantConsentButton.
  ///
  /// In en, this message translates to:
  /// **'Grant consent'**
  String get grantConsentButton;

  /// No description provided for @withdrawDpDialogTitle.
  ///
  /// In en, this message translates to:
  /// **'Withdraw data processing consent?'**
  String get withdrawDpDialogTitle;

  /// No description provided for @withdrawDpDialogBody.
  ///
  /// In en, this message translates to:
  /// **'This will sign your child out of the student app immediately and pause ID card attendance scans. Only a linked parent can grant consent again.'**
  String get withdrawDpDialogBody;

  /// No description provided for @keepConsentButton.
  ///
  /// In en, this message translates to:
  /// **'Keep consent'**
  String get keepConsentButton;

  /// No description provided for @resetStudentPasswordTitle.
  ///
  /// In en, this message translates to:
  /// **'Reset Student Password'**
  String get resetStudentPasswordTitle;

  /// No description provided for @resetStudentPasswordReadyDesc.
  ///
  /// In en, this message translates to:
  /// **'Create a one-time 8-character code valid for 2 hours. Generating a code immediately signs the student out of existing devices.'**
  String get resetStudentPasswordReadyDesc;

  /// No description provided for @resetStudentPasswordPendingDesc.
  ///
  /// In en, this message translates to:
  /// **'Your child must complete student account activation before a password reset code can be issued.'**
  String get resetStudentPasswordPendingDesc;

  /// No description provided for @resetCodeErrorTitle.
  ///
  /// In en, this message translates to:
  /// **'Could not issue reset code'**
  String get resetCodeErrorTitle;

  /// No description provided for @creatingCodeLabel.
  ///
  /// In en, this message translates to:
  /// **'Creating code...'**
  String get creatingCodeLabel;

  /// No description provided for @generateResetCodeButton.
  ///
  /// In en, this message translates to:
  /// **'Generate one-time reset code'**
  String get generateResetCodeButton;

  /// No description provided for @yourConsentLogTitle.
  ///
  /// In en, this message translates to:
  /// **'Your consent log'**
  String get yourConsentLogTitle;

  /// No description provided for @yourConsentLogSubtitle.
  ///
  /// In en, this message translates to:
  /// **'Append-only record of consent actions recorded under your parent account.'**
  String get yourConsentLogSubtitle;

  /// No description provided for @noConsentLogYet.
  ///
  /// In en, this message translates to:
  /// **'No consent changes have been recorded from your account yet.'**
  String get noConsentLogYet;

  /// No description provided for @captureChannelOffline.
  ///
  /// In en, this message translates to:
  /// **'School office form'**
  String get captureChannelOffline;

  /// No description provided for @captureChannelMobile.
  ///
  /// In en, this message translates to:
  /// **'Mobile app'**
  String get captureChannelMobile;

  /// No description provided for @captureChannelWeb.
  ///
  /// In en, this message translates to:
  /// **'Web portal'**
  String get captureChannelWeb;

  /// No description provided for @oneTimeResetCodeTitle.
  ///
  /// In en, this message translates to:
  /// **'One-time student reset code'**
  String get oneTimeResetCodeTitle;

  /// No description provided for @oneTimeResetCodeBody.
  ///
  /// In en, this message translates to:
  /// **'Share this code directly with {name} so they can choose a new password from Redeem Reset Code. It disappears once you close this box.'**
  String oneTimeResetCodeBody(String name);

  /// No description provided for @resetSlipExpiryInfo.
  ///
  /// In en, this message translates to:
  /// **'Expires {expires} · Active student sessions closed ({count}).'**
  String resetSlipExpiryInfo(String expires, int count);

  /// No description provided for @doneClearCodeButton.
  ///
  /// In en, this message translates to:
  /// **'Done, clear code'**
  String get doneClearCodeButton;

  /// No description provided for @studentIdentityTitle.
  ///
  /// In en, this message translates to:
  /// **'Student Identity'**
  String get studentIdentityTitle;

  /// No description provided for @studentNameLabel.
  ///
  /// In en, this message translates to:
  /// **'Student name'**
  String get studentNameLabel;

  /// No description provided for @myAttendanceCardTitle.
  ///
  /// In en, this message translates to:
  /// **'My attendance'**
  String get myAttendanceCardTitle;

  /// No description provided for @couldNotLoadAttendanceTitle.
  ///
  /// In en, this message translates to:
  /// **'Could not load attendance'**
  String get couldNotLoadAttendanceTitle;

  /// No description provided for @noMarksThisMonth.
  ///
  /// In en, this message translates to:
  /// **'No attendance marks recorded yet this month.'**
  String get noMarksThisMonth;

  /// No description provided for @viewAttendanceButton.
  ///
  /// In en, this message translates to:
  /// **'View Attendance'**
  String get viewAttendanceButton;

  /// No description provided for @myAttendanceScreenTitle.
  ///
  /// In en, this message translates to:
  /// **'My Attendance'**
  String get myAttendanceScreenTitle;

  /// No description provided for @myAttendanceScreenSubtitle.
  ///
  /// In en, this message translates to:
  /// **'Daily attendance record (up to 93 days per range)'**
  String get myAttendanceScreenSubtitle;

  /// No description provided for @unmarkedDaysNote.
  ///
  /// In en, this message translates to:
  /// **'Unmarked school days are listed as Not marked rather than Absent.'**
  String get unmarkedDaysNote;

  /// No description provided for @parentalConsentGateTitle.
  ///
  /// In en, this message translates to:
  /// **'Parental consent required'**
  String get parentalConsentGateTitle;

  /// No description provided for @parentalConsentGateTodayBody.
  ///
  /// In en, this message translates to:
  /// **'Student portal access is currently paused because parental data processing consent is missing or withdrawn. Ask your parent or school office to enable it.'**
  String get parentalConsentGateTodayBody;

  /// No description provided for @parentalConsentGateAttendanceBody.
  ///
  /// In en, this message translates to:
  /// **'Parental data processing consent is missing or withdrawn. Ask your parent or school office to enable consent before accessing attendance.'**
  String get parentalConsentGateAttendanceBody;

  /// No description provided for @returnToSignInButton.
  ///
  /// In en, this message translates to:
  /// **'Return to sign in'**
  String get returnToSignInButton;

  /// No description provided for @unavailableValue.
  ///
  /// In en, this message translates to:
  /// **'Unavailable'**
  String get unavailableValue;

  /// No description provided for @syllabusPlanTitle.
  ///
  /// In en, this message translates to:
  /// **'Syllabus Plan'**
  String get syllabusPlanTitle;

  /// No description provided for @syllabusPlanSubtitle.
  ///
  /// In en, this message translates to:
  /// **'Track chapters, mark lessons taught, and inspect calendar shifts'**
  String get syllabusPlanSubtitle;

  /// No description provided for @subjectSyllabusShortcut.
  ///
  /// In en, this message translates to:
  /// **'Subject Syllabus'**
  String get subjectSyllabusShortcut;

  /// No description provided for @markTaughtTodayButton.
  ///
  /// In en, this message translates to:
  /// **'Mark Taught Today'**
  String get markTaughtTodayButton;

  /// No description provided for @lessonTaughtStatus.
  ///
  /// In en, this message translates to:
  /// **'Taught'**
  String get lessonTaughtStatus;

  /// No description provided for @lessonPlannedStatus.
  ///
  /// In en, this message translates to:
  /// **'Planned'**
  String get lessonPlannedStatus;

  /// No description provided for @lessonShiftedStatus.
  ///
  /// In en, this message translates to:
  /// **'Shifted'**
  String get lessonShiftedStatus;

  /// No description provided for @lessonInProgressStatus.
  ///
  /// In en, this message translates to:
  /// **'In Progress'**
  String get lessonInProgressStatus;

  /// No description provided for @shiftPendingBadge.
  ///
  /// In en, this message translates to:
  /// **'+{days} days pending approval'**
  String shiftPendingBadge(int days);

  /// No description provided for @shiftApprovedBadge.
  ///
  /// In en, this message translates to:
  /// **'Shifted +{days} days'**
  String shiftApprovedBadge(int days);

  /// No description provided for @noSyllabusYet.
  ///
  /// In en, this message translates to:
  /// **'No syllabus chapters added for this section yet.'**
  String get noSyllabusYet;

  /// No description provided for @openLessonPageButton.
  ///
  /// In en, this message translates to:
  /// **'Lesson Page'**
  String get openLessonPageButton;

  /// No description provided for @allSubjectsOption.
  ///
  /// In en, this message translates to:
  /// **'All Subjects'**
  String get allSubjectsOption;

  /// No description provided for @lessonPageTitle.
  ///
  /// In en, this message translates to:
  /// **'Lesson Page'**
  String get lessonPageTitle;

  /// No description provided for @lessonNotesTitle.
  ///
  /// In en, this message translates to:
  /// **'Lesson Summary Notes'**
  String get lessonNotesTitle;

  /// No description provided for @lessonNotesHint.
  ///
  /// In en, this message translates to:
  /// **'Write simple notes that help students revise this lesson...'**
  String get lessonNotesHint;

  /// No description provided for @shareNotesWithStudentsLabel.
  ///
  /// In en, this message translates to:
  /// **'Share summary notes with students and parents'**
  String get shareNotesWithStudentsLabel;

  /// No description provided for @saveNotesButton.
  ///
  /// In en, this message translates to:
  /// **'Save Notes'**
  String get saveNotesButton;

  /// No description provided for @notesSavedSuccess.
  ///
  /// In en, this message translates to:
  /// **'Lesson notes saved.'**
  String get notesSavedSuccess;

  /// No description provided for @topicMarkedTaughtSuccess.
  ///
  /// In en, this message translates to:
  /// **'Lesson marked taught today.'**
  String get topicMarkedTaughtSuccess;

  /// No description provided for @draftAiSummaryButton.
  ///
  /// In en, this message translates to:
  /// **'Draft Summary with Assistant'**
  String get draftAiSummaryButton;

  /// No description provided for @draftingSummaryLabel.
  ///
  /// In en, this message translates to:
  /// **'Drafting summary...'**
  String get draftingSummaryLabel;

  /// No description provided for @aiSummaryDraftTitle.
  ///
  /// In en, this message translates to:
  /// **'Suggested Lesson Summary Draft'**
  String get aiSummaryDraftTitle;

  /// No description provided for @aiSummaryDraftDisclaimer.
  ///
  /// In en, this message translates to:
  /// **'Review and edit before sharing with students.'**
  String get aiSummaryDraftDisclaimer;

  /// No description provided for @applySummaryToNotesButton.
  ///
  /// In en, this message translates to:
  /// **'Use Draft in Notes'**
  String get applySummaryToNotesButton;

  /// No description provided for @learningResourcesSectionTitle.
  ///
  /// In en, this message translates to:
  /// **'Curated Learning Resources'**
  String get learningResourcesSectionTitle;

  /// No description provided for @approveResourceButton.
  ///
  /// In en, this message translates to:
  /// **'Approve'**
  String get approveResourceButton;

  /// No description provided for @skipResourceButton.
  ///
  /// In en, this message translates to:
  /// **'Skip'**
  String get skipResourceButton;

  /// No description provided for @resourceApprovedStatus.
  ///
  /// In en, this message translates to:
  /// **'Approved'**
  String get resourceApprovedStatus;

  /// No description provided for @resourceSuggestedStatus.
  ///
  /// In en, this message translates to:
  /// **'Suggested'**
  String get resourceSuggestedStatus;

  /// No description provided for @resourceSkippedStatus.
  ///
  /// In en, this message translates to:
  /// **'Skipped'**
  String get resourceSkippedStatus;

  /// No description provided for @noResourcesForChapter.
  ///
  /// In en, this message translates to:
  /// **'No resources attached to this chapter yet.'**
  String get noResourcesForChapter;

  /// No description provided for @studentPulseTitle.
  ///
  /// In en, this message translates to:
  /// **'Student Comprehension Pulse'**
  String get studentPulseTitle;

  /// No description provided for @learningResourcesTitle.
  ///
  /// In en, this message translates to:
  /// **'Learning Resources'**
  String get learningResourcesTitle;

  /// No description provided for @learningResourcesSubtitle.
  ///
  /// In en, this message translates to:
  /// **'Teacher-approved videos, notes, and guides'**
  String get learningResourcesSubtitle;

  /// No description provided for @teacherApprovedBadge.
  ///
  /// In en, this message translates to:
  /// **'Teacher Approved'**
  String get teacherApprovedBadge;

  /// No description provided for @noApprovedResourcesYet.
  ///
  /// In en, this message translates to:
  /// **'No approved resources shared for your section yet.'**
  String get noApprovedResourcesYet;

  /// No description provided for @sharedLessonSummariesTitle.
  ///
  /// In en, this message translates to:
  /// **'Shared Lesson Summaries'**
  String get sharedLessonSummariesTitle;

  /// No description provided for @lessonCheckTitle.
  ///
  /// In en, this message translates to:
  /// **'Lesson Check'**
  String get lessonCheckTitle;

  /// No description provided for @lessonCheckPrompt.
  ///
  /// In en, this message translates to:
  /// **'How clear was this topic for you?'**
  String get lessonCheckPrompt;

  /// No description provided for @understandingUnderstood.
  ///
  /// In en, this message translates to:
  /// **'Yes, I understood clearly'**
  String get understandingUnderstood;

  /// No description provided for @understandingPartly.
  ///
  /// In en, this message translates to:
  /// **'Partly, need 1 example'**
  String get understandingPartly;

  /// No description provided for @understandingNeedsHelp.
  ///
  /// In en, this message translates to:
  /// **'Need help with this topic'**
  String get understandingNeedsHelp;

  /// No description provided for @trickyNoteLabel.
  ///
  /// In en, this message translates to:
  /// **'Optional note for your teacher'**
  String get trickyNoteLabel;

  /// No description provided for @trickyNoteHint.
  ///
  /// In en, this message translates to:
  /// **'Share one part that felt tricky...'**
  String get trickyNoteHint;

  /// No description provided for @submitLessonCheckButton.
  ///
  /// In en, this message translates to:
  /// **'Save Lesson Check'**
  String get submitLessonCheckButton;

  /// No description provided for @lessonCheckSavedSuccess.
  ///
  /// In en, this message translates to:
  /// **'Your response was saved for your teacher.'**
  String get lessonCheckSavedSuccess;

  /// No description provided for @checkUnderstandingButton.
  ///
  /// In en, this message translates to:
  /// **'Check Understanding'**
  String get checkUnderstandingButton;

  /// No description provided for @openLearningResourcesButton.
  ///
  /// In en, this message translates to:
  /// **'Open Learning Resources'**
  String get openLearningResourcesButton;

  /// No description provided for @parentalConsentGateResourcesBody.
  ///
  /// In en, this message translates to:
  /// **'Parental data processing consent is missing or withdrawn. Ask your parent or school office to enable consent before accessing learning resources.'**
  String get parentalConsentGateResourcesBody;

  /// No description provided for @homeworkTitle.
  ///
  /// In en, this message translates to:
  /// **'Homework'**
  String get homeworkTitle;

  /// No description provided for @homeworkAndSubmissionsTitle.
  ///
  /// In en, this message translates to:
  /// **'Homework & Submissions'**
  String get homeworkAndSubmissionsTitle;

  /// No description provided for @createHomeworkButton.
  ///
  /// In en, this message translates to:
  /// **'New Homework'**
  String get createHomeworkButton;

  /// No description provided for @homeworkTitleLabel.
  ///
  /// In en, this message translates to:
  /// **'Homework title'**
  String get homeworkTitleLabel;

  /// No description provided for @homeworkInstructionsLabel.
  ///
  /// In en, this message translates to:
  /// **'Instructions for students'**
  String get homeworkInstructionsLabel;

  /// No description provided for @maxMarksLabel.
  ///
  /// In en, this message translates to:
  /// **'Maximum marks (optional)'**
  String get maxMarksLabel;

  /// No description provided for @homeworkStatusPublished.
  ///
  /// In en, this message translates to:
  /// **'Published'**
  String get homeworkStatusPublished;

  /// No description provided for @homeworkStatusDraft.
  ///
  /// In en, this message translates to:
  /// **'Draft'**
  String get homeworkStatusDraft;

  /// No description provided for @homeworkStatusClosed.
  ///
  /// In en, this message translates to:
  /// **'Closed'**
  String get homeworkStatusClosed;

  /// No description provided for @submissionsLabel.
  ///
  /// In en, this message translates to:
  /// **'Submissions'**
  String get submissionsLabel;

  /// No description provided for @pendingStatusLabel.
  ///
  /// In en, this message translates to:
  /// **'Pending'**
  String get pendingStatusLabel;

  /// No description provided for @submittedStatusLabel.
  ///
  /// In en, this message translates to:
  /// **'Submitted'**
  String get submittedStatusLabel;

  /// No description provided for @lateStatusLabel.
  ///
  /// In en, this message translates to:
  /// **'Late'**
  String get lateStatusLabel;

  /// No description provided for @gradedStatusLabel.
  ///
  /// In en, this message translates to:
  /// **'Graded'**
  String get gradedStatusLabel;

  /// No description provided for @needsRedoStatusLabel.
  ///
  /// In en, this message translates to:
  /// **'Needs Redo'**
  String get needsRedoStatusLabel;

  /// No description provided for @sendReminderButton.
  ///
  /// In en, this message translates to:
  /// **'Send Gentle Reminder'**
  String get sendReminderButton;

  /// No description provided for @reminderSentSuccess.
  ///
  /// In en, this message translates to:
  /// **'Reminder recorded for student.'**
  String get reminderSentSuccess;

  /// No description provided for @gradeSubmissionButton.
  ///
  /// In en, this message translates to:
  /// **'Grade'**
  String get gradeSubmissionButton;

  /// No description provided for @scoreLabel.
  ///
  /// In en, this message translates to:
  /// **'Score'**
  String get scoreLabel;

  /// No description provided for @feedbackLabel.
  ///
  /// In en, this message translates to:
  /// **'Feedback for student'**
  String get feedbackLabel;

  /// No description provided for @saveGradeButton.
  ///
  /// In en, this message translates to:
  /// **'Save Grade'**
  String get saveGradeButton;

  /// No description provided for @noHomeworkForSection.
  ///
  /// In en, this message translates to:
  /// **'No homework tasks created for this section yet.'**
  String get noHomeworkForSection;

  /// No description provided for @studentDoubtsTitle.
  ///
  /// In en, this message translates to:
  /// **'Student Doubts'**
  String get studentDoubtsTitle;

  /// No description provided for @draftAiReplyButton.
  ///
  /// In en, this message translates to:
  /// **'Draft Reply Suggestion'**
  String get draftAiReplyButton;

  /// No description provided for @draftingReplyLabel.
  ///
  /// In en, this message translates to:
  /// **'Drafting suggestion...'**
  String get draftingReplyLabel;

  /// No description provided for @aiReplyDraftTitle.
  ///
  /// In en, this message translates to:
  /// **'Teacher-Only Reply Suggestion'**
  String get aiReplyDraftTitle;

  /// No description provided for @aiReplyDraftDisclaimer.
  ///
  /// In en, this message translates to:
  /// **'Students never see this draft until you review, edit, and send it.'**
  String get aiReplyDraftDisclaimer;

  /// No description provided for @useDraftReplyButton.
  ///
  /// In en, this message translates to:
  /// **'Copy Draft into Reply'**
  String get useDraftReplyButton;

  /// No description provided for @sendVerifiedReplyButton.
  ///
  /// In en, this message translates to:
  /// **'Send Verified Reply'**
  String get sendVerifiedReplyButton;

  /// No description provided for @markResolvedButton.
  ///
  /// In en, this message translates to:
  /// **'Mark Resolved'**
  String get markResolvedButton;

  /// No description provided for @teacherReplyHint.
  ///
  /// In en, this message translates to:
  /// **'Write your clear explanation for the student...'**
  String get teacherReplyHint;

  /// No description provided for @doubtStatusOpen.
  ///
  /// In en, this message translates to:
  /// **'Open'**
  String get doubtStatusOpen;

  /// No description provided for @doubtStatusAnswered.
  ///
  /// In en, this message translates to:
  /// **'Answered'**
  String get doubtStatusAnswered;

  /// No description provided for @doubtStatusResolved.
  ///
  /// In en, this message translates to:
  /// **'Resolved'**
  String get doubtStatusResolved;

  /// No description provided for @noDoubtsInQueue.
  ///
  /// In en, this message translates to:
  /// **'No student doubts match your current filter.'**
  String get noDoubtsInQueue;

  /// No description provided for @submitHomeworkTitle.
  ///
  /// In en, this message translates to:
  /// **'Submit Homework'**
  String get submitHomeworkTitle;

  /// No description provided for @myHomeworkTitle.
  ///
  /// In en, this message translates to:
  /// **'My Homework'**
  String get myHomeworkTitle;

  /// No description provided for @yourAnswerLabel.
  ///
  /// In en, this message translates to:
  /// **'Your answer or summary'**
  String get yourAnswerLabel;

  /// No description provided for @yourAnswerHint.
  ///
  /// In en, this message translates to:
  /// **'Write what you solved or add notes for your teacher...'**
  String get yourAnswerHint;

  /// No description provided for @submitWorkButton.
  ///
  /// In en, this message translates to:
  /// **'Submit Homework'**
  String get submitWorkButton;

  /// No description provided for @attachFileButton.
  ///
  /// In en, this message translates to:
  /// **'Attach Photo or PDF'**
  String get attachFileButton;

  /// No description provided for @overdueBadge.
  ///
  /// In en, this message translates to:
  /// **'Past due'**
  String get overdueBadge;

  /// No description provided for @askDoubtTitle.
  ///
  /// In en, this message translates to:
  /// **'Ask a Doubt'**
  String get askDoubtTitle;

  /// No description provided for @myDoubtsTitle.
  ///
  /// In en, this message translates to:
  /// **'My Doubts'**
  String get myDoubtsTitle;

  /// No description provided for @newQuestionButton.
  ///
  /// In en, this message translates to:
  /// **'Ask Question'**
  String get newQuestionButton;

  /// No description provided for @selectSubjectLabel.
  ///
  /// In en, this message translates to:
  /// **'Subject'**
  String get selectSubjectLabel;

  /// No description provided for @questionTitleLabel.
  ///
  /// In en, this message translates to:
  /// **'Short question title'**
  String get questionTitleLabel;

  /// No description provided for @questionDetailsLabel.
  ///
  /// In en, this message translates to:
  /// **'Describe what felt confusing'**
  String get questionDetailsLabel;

  /// No description provided for @sendQuestionButton.
  ///
  /// In en, this message translates to:
  /// **'Send Question to Teacher'**
  String get sendQuestionButton;

  /// No description provided for @followUpHint.
  ///
  /// In en, this message translates to:
  /// **'Write a follow-up question...'**
  String get followUpHint;

  /// No description provided for @sendFollowUpButton.
  ///
  /// In en, this message translates to:
  /// **'Send Follow-Up'**
  String get sendFollowUpButton;

  /// No description provided for @doubtAnswerPendingHint.
  ///
  /// In en, this message translates to:
  /// **'Your question has been sent directly to your subject teacher.'**
  String get doubtAnswerPendingHint;

  /// No description provided for @noHomeworkAssignedYet.
  ///
  /// In en, this message translates to:
  /// **'No homework assigned to your section yet.'**
  String get noHomeworkAssignedYet;

  /// No description provided for @noDoubtsAskedYet.
  ///
  /// In en, this message translates to:
  /// **'You have not asked any doubts yet.'**
  String get noDoubtsAskedYet;

  /// No description provided for @parentalConsentGateHomeworkBody.
  ///
  /// In en, this message translates to:
  /// **'Parental data processing consent is missing or withdrawn. Ask your parent or school office to enable consent before accessing homework.'**
  String get parentalConsentGateHomeworkBody;

  /// No description provided for @parentalConsentGateDoubtsBody.
  ///
  /// In en, this message translates to:
  /// **'Parental data processing consent is missing or withdrawn. Ask your parent or school office to enable consent before asking doubts.'**
  String get parentalConsentGateDoubtsBody;

  /// No description provided for @homeworkAndQuizTitle.
  ///
  /// In en, this message translates to:
  /// **'Homework & Quiz'**
  String get homeworkAndQuizTitle;

  /// No description provided for @childHomeworkProgressTitle.
  ///
  /// In en, this message translates to:
  /// **'Homework Progress'**
  String get childHomeworkProgressTitle;

  /// No description provided for @childDoubtsSummaryTitle.
  ///
  /// In en, this message translates to:
  /// **'Academic Doubts Summary'**
  String get childDoubtsSummaryTitle;

  /// No description provided for @quizzesComingSoonNotice.
  ///
  /// In en, this message translates to:
  /// **'Daily quizzes and marks entry will unlock in the upcoming assessment release.'**
  String get quizzesComingSoonNotice;

  /// No description provided for @noChildHomeworkYet.
  ///
  /// In en, this message translates to:
  /// **'No homework published for your child yet.'**
  String get noChildHomeworkYet;

  /// No description provided for @openDoubtsCountLabel.
  ///
  /// In en, this message translates to:
  /// **'Open'**
  String get openDoubtsCountLabel;

  /// No description provided for @answeredDoubtsCountLabel.
  ///
  /// In en, this message translates to:
  /// **'Answered'**
  String get answeredDoubtsCountLabel;

  /// No description provided for @resolvedDoubtsCountLabel.
  ///
  /// In en, this message translates to:
  /// **'Resolved'**
  String get resolvedDoubtsCountLabel;

  /// No description provided for @questionPaperBuilderTitle.
  ///
  /// In en, this message translates to:
  /// **'Question Paper Builder'**
  String get questionPaperBuilderTitle;

  /// No description provided for @generatePaperDraftButton.
  ///
  /// In en, this message translates to:
  /// **'Generate Paper Draft'**
  String get generatePaperDraftButton;

  /// No description provided for @easyMarksLabel.
  ///
  /// In en, this message translates to:
  /// **'Easy marks'**
  String get easyMarksLabel;

  /// No description provided for @mediumMarksLabel.
  ///
  /// In en, this message translates to:
  /// **'Medium marks'**
  String get mediumMarksLabel;

  /// No description provided for @hardMarksLabel.
  ///
  /// In en, this message translates to:
  /// **'Hard marks'**
  String get hardMarksLabel;

  /// No description provided for @shuffleQuestionsButton.
  ///
  /// In en, this message translates to:
  /// **'Shuffle Order'**
  String get shuffleQuestionsButton;

  /// No description provided for @submitForApprovalButton.
  ///
  /// In en, this message translates to:
  /// **'Submit for Approval'**
  String get submitForApprovalButton;

  /// No description provided for @verifyQuestionButton.
  ///
  /// In en, this message translates to:
  /// **'Verify'**
  String get verifyQuestionButton;

  /// No description provided for @verifiedBadge.
  ///
  /// In en, this message translates to:
  /// **'Verified'**
  String get verifiedBadge;

  /// No description provided for @needsReviewBadge.
  ///
  /// In en, this message translates to:
  /// **'Needs review'**
  String get needsReviewBadge;

  /// No description provided for @paperSubmittedSuccess.
  ///
  /// In en, this message translates to:
  /// **'Question paper submitted for approval.'**
  String get paperSubmittedSuccess;

  /// No description provided for @noQuestionPapersYet.
  ///
  /// In en, this message translates to:
  /// **'No question papers drafted for this section yet.'**
  String get noQuestionPapersYet;

  /// No description provided for @enterMarksTitle.
  ///
  /// In en, this message translates to:
  /// **'Enter Marks'**
  String get enterMarksTitle;

  /// No description provided for @newAssessmentButton.
  ///
  /// In en, this message translates to:
  /// **'New Assessment'**
  String get newAssessmentButton;

  /// No description provided for @assessmentTitleLabel.
  ///
  /// In en, this message translates to:
  /// **'Assessment title'**
  String get assessmentTitleLabel;

  /// No description provided for @termLabelText.
  ///
  /// In en, this message translates to:
  /// **'Term (e.g. Term 1)'**
  String get termLabelText;

  /// No description provided for @maxMarksShortLabel.
  ///
  /// In en, this message translates to:
  /// **'Maximum marks'**
  String get maxMarksShortLabel;

  /// No description provided for @passMarksLabel.
  ///
  /// In en, this message translates to:
  /// **'Passing marks'**
  String get passMarksLabel;

  /// No description provided for @saveDraftMarksButton.
  ///
  /// In en, this message translates to:
  /// **'Save Draft Marks'**
  String get saveDraftMarksButton;

  /// No description provided for @publishMarksButton.
  ///
  /// In en, this message translates to:
  /// **'Publish Marks'**
  String get publishMarksButton;

  /// No description provided for @marksSavedSuccess.
  ///
  /// In en, this message translates to:
  /// **'Draft marks saved successfully.'**
  String get marksSavedSuccess;

  /// No description provided for @marksPublishedSuccess.
  ///
  /// In en, this message translates to:
  /// **'Marks published for students and parents.'**
  String get marksPublishedSuccess;

  /// No description provided for @marksConflictBanner.
  ///
  /// In en, this message translates to:
  /// **'Marks were updated by another teacher. Review the latest roster before saving again.'**
  String get marksConflictBanner;

  /// No description provided for @notEnteredBand.
  ///
  /// In en, this message translates to:
  /// **'Not entered'**
  String get notEnteredBand;

  /// No description provided for @passBand.
  ///
  /// In en, this message translates to:
  /// **'Pass'**
  String get passBand;

  /// No description provided for @needsHelpBand.
  ///
  /// In en, this message translates to:
  /// **'Needs practice'**
  String get needsHelpBand;

  /// No description provided for @markAbsentShort.
  ///
  /// In en, this message translates to:
  /// **'Absent'**
  String get markAbsentShort;

  /// No description provided for @noAssessmentsYet.
  ///
  /// In en, this message translates to:
  /// **'No assessments created for this section yet.'**
  String get noAssessmentsYet;

  /// No description provided for @dailyLessonQuizAction.
  ///
  /// In en, this message translates to:
  /// **'Daily Lesson Quiz'**
  String get dailyLessonQuizAction;

  /// No description provided for @dailyQuizTitle.
  ///
  /// In en, this message translates to:
  /// **'Daily Quiz'**
  String get dailyQuizTitle;

  /// No description provided for @startQuizButton.
  ///
  /// In en, this message translates to:
  /// **'Start Quiz'**
  String get startQuizButton;

  /// No description provided for @viewQuizScoreButton.
  ///
  /// In en, this message translates to:
  /// **'View Score'**
  String get viewQuizScoreButton;

  /// No description provided for @questionProgressLabel.
  ///
  /// In en, this message translates to:
  /// **'Question {current} of {total}'**
  String questionProgressLabel(int current, int total);

  /// No description provided for @nextQuestionButton.
  ///
  /// In en, this message translates to:
  /// **'Next Question'**
  String get nextQuestionButton;

  /// No description provided for @previousQuestionButton.
  ///
  /// In en, this message translates to:
  /// **'Previous'**
  String get previousQuestionButton;

  /// No description provided for @submitQuizButton.
  ///
  /// In en, this message translates to:
  /// **'Submit Quiz'**
  String get submitQuizButton;

  /// No description provided for @quizScoreHeadline.
  ///
  /// In en, this message translates to:
  /// **'Score: {score} / {maxScore} ({percent}%)'**
  String quizScoreHeadline(String score, String maxScore, int percent);

  /// No description provided for @answerExplanationLabel.
  ///
  /// In en, this message translates to:
  /// **'Explanation'**
  String get answerExplanationLabel;

  /// No description provided for @correctAnswerLabel.
  ///
  /// In en, this message translates to:
  /// **'Correct answer'**
  String get correctAnswerLabel;

  /// No description provided for @noQuizzesPublishedYet.
  ///
  /// In en, this message translates to:
  /// **'No published quizzes for your section right now.'**
  String get noQuizzesPublishedYet;

  /// No description provided for @parentalConsentGateQuizBody.
  ///
  /// In en, this message translates to:
  /// **'Parental data processing consent is missing or withdrawn. Ask your parent or school office to enable consent before taking quizzes.'**
  String get parentalConsentGateQuizBody;

  /// No description provided for @resultsTitle.
  ///
  /// In en, this message translates to:
  /// **'Results'**
  String get resultsTitle;

  /// No description provided for @overallPercentageLabel.
  ///
  /// In en, this message translates to:
  /// **'Overall percentage'**
  String get overallPercentageLabel;

  /// No description provided for @strongBandLabel.
  ///
  /// In en, this message translates to:
  /// **'Strong'**
  String get strongBandLabel;

  /// No description provided for @onTrackBandLabel.
  ///
  /// In en, this message translates to:
  /// **'On track'**
  String get onTrackBandLabel;

  /// No description provided for @nextFocusSectionTitle.
  ///
  /// In en, this message translates to:
  /// **'Next Focus Practice'**
  String get nextFocusSectionTitle;

  /// No description provided for @noResultsPublishedYet.
  ///
  /// In en, this message translates to:
  /// **'No term results have been published yet.'**
  String get noResultsPublishedYet;

  /// No description provided for @studyModeTitle.
  ///
  /// In en, this message translates to:
  /// **'Study Mode'**
  String get studyModeTitle;

  /// No description provided for @focusTimerTitle.
  ///
  /// In en, this message translates to:
  /// **'25-Minute Focus Timer'**
  String get focusTimerTitle;

  /// No description provided for @startFocusButton.
  ///
  /// In en, this message translates to:
  /// **'Start Focus'**
  String get startFocusButton;

  /// No description provided for @pauseTimerButton.
  ///
  /// In en, this message translates to:
  /// **'Pause'**
  String get pauseTimerButton;

  /// No description provided for @resetTimerButton.
  ///
  /// In en, this message translates to:
  /// **'Reset'**
  String get resetTimerButton;

  /// No description provided for @hydrationReminderNotice.
  ///
  /// In en, this message translates to:
  /// **'Time for a quick water and stretch break before your next round.'**
  String get hydrationReminderNotice;

  /// No description provided for @taskImWorkingOnLabel.
  ///
  /// In en, this message translates to:
  /// **'What task are you working on?'**
  String get taskImWorkingOnLabel;

  /// No description provided for @taskImWorkingOnHint.
  ///
  /// In en, this message translates to:
  /// **'e.g. Solving linear word problems'**
  String get taskImWorkingOnHint;

  /// No description provided for @askSocraticHintButton.
  ///
  /// In en, this message translates to:
  /// **'Get Study Hint'**
  String get askSocraticHintButton;

  /// No description provided for @studyHintPausedNotice.
  ///
  /// In en, this message translates to:
  /// **'Guided study hints are currently turned off by your school.'**
  String get studyHintPausedNotice;

  /// No description provided for @parentalConsentGateStudyHintBody.
  ///
  /// In en, this message translates to:
  /// **'Guided study hints require active parental data processing consent.'**
  String get parentalConsentGateStudyHintBody;

  /// No description provided for @howYouCanHelpAtHomeTitle.
  ///
  /// In en, this message translates to:
  /// **'How You Can Help at Home'**
  String get howYouCanHelpAtHomeTitle;

  /// No description provided for @reportCardTitle.
  ///
  /// In en, this message translates to:
  /// **'Report Card'**
  String get reportCardTitle;

  /// No description provided for @childQuizProgressTitle.
  ///
  /// In en, this message translates to:
  /// **'Daily Quiz Progress'**
  String get childQuizProgressTitle;

  /// No description provided for @weeklyAverageLabel.
  ///
  /// In en, this message translates to:
  /// **'Weekly average'**
  String get weeklyAverageLabel;

  /// No description provided for @quizzesAttemptedLabel.
  ///
  /// In en, this message translates to:
  /// **'Attempted'**
  String get quizzesAttemptedLabel;

  /// No description provided for @latestQuizScoreLabel.
  ///
  /// In en, this message translates to:
  /// **'Latest quiz'**
  String get latestQuizScoreLabel;

  /// No description provided for @messageTeacherHintButton.
  ///
  /// In en, this message translates to:
  /// **'View Homework & Doubts'**
  String get messageTeacherHintButton;

  /// No description provided for @feesAndReceiptsTitle.
  ///
  /// In en, this message translates to:
  /// **'Fees & Receipts'**
  String get feesAndReceiptsTitle;

  /// No description provided for @totalDueLabel.
  ///
  /// In en, this message translates to:
  /// **'Total due'**
  String get totalDueLabel;

  /// No description provided for @totalPaidLabel.
  ///
  /// In en, this message translates to:
  /// **'Paid this year'**
  String get totalPaidLabel;

  /// No description provided for @manualPaymentNoticeTitle.
  ///
  /// In en, this message translates to:
  /// **'Offline counter & UPI instructions'**
  String get manualPaymentNoticeTitle;

  /// No description provided for @viewReceiptButton.
  ///
  /// In en, this message translates to:
  /// **'View Receipt'**
  String get viewReceiptButton;

  /// No description provided for @receiptNumberLabel.
  ///
  /// In en, this message translates to:
  /// **'Receipt number'**
  String get receiptNumberLabel;

  /// No description provided for @paymentModeLabel.
  ///
  /// In en, this message translates to:
  /// **'Payment mode'**
  String get paymentModeLabel;

  /// No description provided for @recordedByLabel.
  ///
  /// In en, this message translates to:
  /// **'Recorded by'**
  String get recordedByLabel;

  /// No description provided for @noInvoicesYet.
  ///
  /// In en, this message translates to:
  /// **'No fee invoices issued for this child yet.'**
  String get noInvoicesYet;

  /// No description provided for @parentalConsentGateFeesBody.
  ///
  /// In en, this message translates to:
  /// **'Parental data processing consent is missing or withdrawn. Grant consent before viewing child fee records.'**
  String get parentalConsentGateFeesBody;

  /// No description provided for @raiseConcernTitle.
  ///
  /// In en, this message translates to:
  /// **'Raise & Track Concern'**
  String get raiseConcernTitle;

  /// No description provided for @raiseConcernButton.
  ///
  /// In en, this message translates to:
  /// **'Raise Concern'**
  String get raiseConcernButton;

  /// No description provided for @concernSubjectLabel.
  ///
  /// In en, this message translates to:
  /// **'Subject'**
  String get concernSubjectLabel;

  /// No description provided for @concernMessageLabel.
  ///
  /// In en, this message translates to:
  /// **'Describe your concern'**
  String get concernMessageLabel;

  /// No description provided for @attachPhotoImageButton.
  ///
  /// In en, this message translates to:
  /// **'Attach Image (PNG/JPEG)'**
  String get attachPhotoImageButton;

  /// No description provided for @concernSubmittedSuccess.
  ///
  /// In en, this message translates to:
  /// **'Concern ticket raised. The school team has received it.'**
  String get concernSubmittedSuccess;

  /// No description provided for @noConcernsYet.
  ///
  /// In en, this message translates to:
  /// **'No concerns raised for this child yet.'**
  String get noConcernsYet;

  /// No description provided for @parentalConsentGateConcernsBody.
  ///
  /// In en, this message translates to:
  /// **'Parental data processing consent is missing or withdrawn. Grant consent before raising or viewing concerns.'**
  String get parentalConsentGateConcernsBody;

  /// No description provided for @translateNoteButton.
  ///
  /// In en, this message translates to:
  /// **'Translate'**
  String get translateNoteButton;

  /// No description provided for @showOriginalNoteButton.
  ///
  /// In en, this message translates to:
  /// **'Show original'**
  String get showOriginalNoteButton;

  /// No description provided for @slaDelayedBadge.
  ///
  /// In en, this message translates to:
  /// **'SLA Delayed'**
  String get slaDelayedBadge;

  /// No description provided for @trustDashboardTitle.
  ///
  /// In en, this message translates to:
  /// **'Trust Dashboard'**
  String get trustDashboardTitle;

  /// No description provided for @promisesMetLabel.
  ///
  /// In en, this message translates to:
  /// **'School service promises'**
  String get promisesMetLabel;

  /// No description provided for @noTrustSlasYet.
  ///
  /// In en, this message translates to:
  /// **'No Trust SLA commitments configured yet.'**
  String get noTrustSlasYet;

  /// No description provided for @statusMetBadge.
  ///
  /// In en, this message translates to:
  /// **'Met'**
  String get statusMetBadge;

  /// No description provided for @statusDelayedBadge.
  ///
  /// In en, this message translates to:
  /// **'Delayed'**
  String get statusDelayedBadge;

  /// No description provided for @statusNoDataBadge.
  ///
  /// In en, this message translates to:
  /// **'No activity yet'**
  String get statusNoDataBadge;

  /// No description provided for @assignedConcernsTitle.
  ///
  /// In en, this message translates to:
  /// **'Assigned Concerns & Trust SLAs'**
  String get assignedConcernsTitle;

  /// No description provided for @respondConcernButton.
  ///
  /// In en, this message translates to:
  /// **'Respond / Update'**
  String get respondConcernButton;

  /// No description provided for @resolutionSummaryLabel.
  ///
  /// In en, this message translates to:
  /// **'Resolution summary'**
  String get resolutionSummaryLabel;

  /// No description provided for @platinumPassEyebrow.
  ///
  /// In en, this message translates to:
  /// **'PLATINUM STUDENT PASS'**
  String get platinumPassEyebrow;

  /// No description provided for @inspectPassButton.
  ///
  /// In en, this message translates to:
  /// **'Inspect card'**
  String get inspectPassButton;

  /// No description provided for @resetPassViewButton.
  ///
  /// In en, this message translates to:
  /// **'Reset tilt'**
  String get resetPassViewButton;

  /// No description provided for @verifiedStudentIdBadge.
  ///
  /// In en, this message translates to:
  /// **'Verified Identity'**
  String get verifiedStudentIdBadge;

  /// No description provided for @aiDraftReviewBadge.
  ///
  /// In en, this message translates to:
  /// **'AI Draft · Review Required'**
  String get aiDraftReviewBadge;

  /// No description provided for @deterministicLedgerBadge.
  ///
  /// In en, this message translates to:
  /// **'Verified Ledger'**
  String get deterministicLedgerBadge;

  /// No description provided for @allIndiaBoardTag.
  ///
  /// In en, this message translates to:
  /// **'All-Board Accredited'**
  String get allIndiaBoardTag;

  /// No description provided for @conceptMindMapsTitle.
  ///
  /// In en, this message translates to:
  /// **'Concept Mind Maps'**
  String get conceptMindMapsTitle;

  /// No description provided for @noMindMapsYet.
  ///
  /// In en, this message translates to:
  /// **'No teacher-verified concept mind maps have been released for your section yet.'**
  String get noMindMapsYet;

  /// No description provided for @tapConceptNodeHint.
  ///
  /// In en, this message translates to:
  /// **'Tap any concept card below to explore connections and revision notes.'**
  String get tapConceptNodeHint;

  /// No description provided for @verifiedForStudyBadge.
  ///
  /// In en, this message translates to:
  /// **'Verified for Study'**
  String get verifiedForStudyBadge;

  /// No description provided for @practiceModelPapersTitle.
  ///
  /// In en, this message translates to:
  /// **'Practice Model Papers'**
  String get practiceModelPapersTitle;

  /// No description provided for @noModelPapersYet.
  ///
  /// In en, this message translates to:
  /// **'No teacher-verified prediction practice papers are available yet.'**
  String get noModelPapersYet;

  /// No description provided for @startPracticeButton.
  ///
  /// In en, this message translates to:
  /// **'Start Practice'**
  String get startPracticeButton;

  /// No description provided for @submitPracticeButton.
  ///
  /// In en, this message translates to:
  /// **'Submit Practice Paper'**
  String get submitPracticeButton;

  /// No description provided for @predictedWeightageTitle.
  ///
  /// In en, this message translates to:
  /// **'Predicted Chapter Weightage'**
  String get predictedWeightageTitle;

  /// No description provided for @timeRemainingLabel.
  ///
  /// In en, this message translates to:
  /// **'Time left'**
  String get timeRemainingLabel;

  /// No description provided for @answerKeyAfterSubmitHint.
  ///
  /// In en, this message translates to:
  /// **'Answers and explanations unlock strictly after submitting this practice paper.'**
  String get answerKeyAfterSubmitHint;

  /// No description provided for @practiceScoreHeadline.
  ///
  /// In en, this message translates to:
  /// **'Practice Score: {earned} / {total} ({percent}%)'**
  String practiceScoreHeadline(int earned, int total, int percent);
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
      <String>['en', 'hi', 'mr'].contains(locale.languageCode);

  @override
  bool shouldReload(_AppLocalizationsDelegate old) => false;
}

AppLocalizations lookupAppLocalizations(Locale locale) {
  // Lookup logic when only language code is specified.
  switch (locale.languageCode) {
    case 'en':
      return AppLocalizationsEn();
    case 'hi':
      return AppLocalizationsHi();
    case 'mr':
      return AppLocalizationsMr();
  }

  throw FlutterError(
    'AppLocalizations.delegate failed to load unsupported locale "$locale". This is likely '
    'an issue with the localizations generation tool. Please file an issue '
    'on GitHub with a reproducible sample app and the gen-l10n configuration '
    'that was used.',
  );
}
