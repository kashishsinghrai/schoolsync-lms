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
  String get roleLabel => 'Role';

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
  String get sessionNoticeTitle => 'Session notice';

  @override
  String get signInFailedTitle => 'Sign in failed';

  @override
  String get signInConnectionError =>
      'Could not reach the sign-in service. Check your connection and try again.';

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

  @override
  String get cancelButton => 'Cancel';

  @override
  String get retryButton => 'Retry';

  @override
  String get languageLabel => 'Language';

  @override
  String get languageHint => 'Choose your preferred display language.';

  @override
  String get schoolDetailLabel => 'School';

  @override
  String get emailDetailLabel => 'Email';

  @override
  String get phoneDetailLabel => 'Phone';

  @override
  String get admissionNumberDetailLabel => 'Admission Number';

  @override
  String get cardCodeDetailLabel => 'Card Code';

  @override
  String get userRoleFallback => 'User';

  @override
  String helloGreeting(String name) {
    return 'Hello, $name';
  }

  @override
  String welcomeStudentGreeting(String name) {
    return 'Welcome, $name';
  }

  @override
  String familyPortalForSchool(String school) {
    return '$school · Family portal';
  }

  @override
  String get familyPortalFallback => 'Family attendance and consent portal';

  @override
  String studentPortalForSchool(String school) {
    return '$school · Student portal';
  }

  @override
  String get studentPortalFallback => 'Student attendance portal';

  @override
  String switchChildLabel(int count) {
    return 'Switch child ($count)';
  }

  @override
  String gradeWithLevel(int level) {
    return 'Grade $level';
  }

  @override
  String get relationshipMother => 'Mother';

  @override
  String get relationshipFather => 'Father';

  @override
  String get relationshipGuardian => 'Guardian';

  @override
  String get relationshipLegalGuardian => 'Legal guardian';

  @override
  String get relationshipGrandparent => 'Grandparent';

  @override
  String get relationshipDefault => 'Parent / Guardian';

  @override
  String get loadChildrenErrorTitle => 'Could not load linked children';

  @override
  String get noLinkedChildrenTitle => 'No linked children yet';

  @override
  String get noLinkedChildrenBody =>
      'Ask your school office to link your child to this parent account.';

  @override
  String get studentPortalPausedTitle => 'Student portal access is paused';

  @override
  String get studentPortalPausedBody =>
      'Data processing consent is missing or withdrawn. Attendance history stays visible here, while student activation and ID card scans are paused.';

  @override
  String get cardScanPausedTitle => 'ID card scan consent is paused';

  @override
  String get cardScanPausedBody =>
      'ID card attendance scan consent is paused. Classroom roster marking remains available.';

  @override
  String get reviewConsentsButton => 'Review consents';

  @override
  String get attendanceOverviewTitle => 'Attendance overview';

  @override
  String get fullHistoryButton => 'Full history';

  @override
  String get attendanceUnavailableTitle => 'Attendance unavailable';

  @override
  String latestAttendanceLabel(String date) {
    return 'Latest: $date';
  }

  @override
  String get noDailyRecordsInWindow =>
      'No daily records found in the current window.';

  @override
  String get studentRecordSafetyTitle => 'Student record & safety';

  @override
  String get studentAccountLabel => 'Student account';

  @override
  String get studentActivatedLabel => 'Activated';

  @override
  String get studentWaitingActivationLabel => 'Waiting for student activation';

  @override
  String get manageConsentsResetButton => 'Manage consents & password reset';

  @override
  String get childAttendanceTitle => 'Child Attendance';

  @override
  String get childAttendanceSubtitle =>
      'Daily attendance history (up to 93 days per range)';

  @override
  String get dpWithdrawnBannerTitle => 'Data processing consent withdrawn';

  @override
  String get dpWithdrawnBannerBody =>
      'Existing attendance records remain visible to linked parents for accountability, while student activation and ID card scans stay paused.';

  @override
  String get unableToUpdateAttendanceTitle =>
      'Unable to update attendance view';

  @override
  String get noLinkedChildAttendanceHint =>
      'No actively linked children are available for attendance lookup.';

  @override
  String get noAttendanceDaysTitle => 'No attendance days in this range';

  @override
  String get noAttendanceDaysParentHint =>
      'Days without recorded marks appear as Not marked once classes take attendance.';

  @override
  String get loadOlderDaysButton => 'Load older days';

  @override
  String get attendanceSummaryTitle => 'Attendance summary';

  @override
  String daysCountLabel(int count) {
    return '$count days';
  }

  @override
  String get statusPresent => 'Present';

  @override
  String get statusAbsent => 'Absent';

  @override
  String get statusLate => 'Late';

  @override
  String get statusHalfDay => 'Half day';

  @override
  String get statusExcused => 'Excused';

  @override
  String get statusNotMarked => 'Not marked';

  @override
  String get consentPendingBadge => 'Consent pending';

  @override
  String get thisMonthFilter => 'This month';

  @override
  String get last7DaysFilter => 'Last 7 days';

  @override
  String get last30DaysFilter => 'Last 30 days';

  @override
  String get last90DaysFilter => 'Last 90 days';

  @override
  String get customFilterButton => 'Custom';

  @override
  String dateRangeHelpText(int days) {
    return 'Select up to $days days';
  }

  @override
  String classSectionAcademicSubtitle(
    String className,
    String sectionName,
    String yearName,
  ) {
    return '$className · Section $sectionName ($yearName)';
  }

  @override
  String get captureModeRoster => 'Roster';

  @override
  String get captureModeCardScan => 'Card Scan';

  @override
  String editedAtLabel(String time) {
    return 'Edited $time';
  }

  @override
  String get editedPlainLabel => 'Edited';

  @override
  String get consentsAccessTitle => 'Consents & Access';

  @override
  String get consentsAccessSubtitle =>
      'Manage permissions and one-time student password resets';

  @override
  String get consentUpdatedTitle => 'Consent updated';

  @override
  String get consentUpdateFailedTitle => 'Consent update failed';

  @override
  String get noLinkedChildConsentsHint =>
      'No actively linked children are available for consent management.';

  @override
  String get parentalRevocationBannerTitle =>
      'Parental revocation stays protected';

  @override
  String get parentalRevocationBannerBody =>
      'If any active parent personally withdraws consent, access stays paused until that parent grants it again. Paper forms at the school office cannot override a personal withdrawal.';

  @override
  String get consentTypeDataProcessing => 'Portal and Record Processing';

  @override
  String get consentTypeDataProcessingDesc =>
      'Required for student portal activation and ongoing student sign-in.';

  @override
  String get consentTypeAttendanceCard => 'ID Card Attendance Scan';

  @override
  String get consentTypeAttendanceCardDesc =>
      'Allows teachers to scan your child card code at school gates. Requires portal processing consent as well.';

  @override
  String get consentTypeCommunications => 'School Communications';

  @override
  String get consentTypeCommunicationsDesc =>
      'Optional notices and attendance messages from the school.';

  @override
  String get consentStatusGranted => 'Granted';

  @override
  String get consentStatusWithdrawn => 'Withdrawn';

  @override
  String get consentStatusPending => 'Pending';

  @override
  String get withdrawButton => 'Withdraw';

  @override
  String get grantConsentButton => 'Grant consent';

  @override
  String get withdrawDpDialogTitle => 'Withdraw data processing consent?';

  @override
  String get withdrawDpDialogBody =>
      'This will sign your child out of the student app immediately and pause ID card attendance scans. Only a linked parent can grant consent again.';

  @override
  String get keepConsentButton => 'Keep consent';

  @override
  String get resetStudentPasswordTitle => 'Reset Student Password';

  @override
  String get resetStudentPasswordReadyDesc =>
      'Create a one-time 8-character code valid for 2 hours. Generating a code immediately signs the student out of existing devices.';

  @override
  String get resetStudentPasswordPendingDesc =>
      'Your child must complete student account activation before a password reset code can be issued.';

  @override
  String get resetCodeErrorTitle => 'Could not issue reset code';

  @override
  String get creatingCodeLabel => 'Creating code...';

  @override
  String get generateResetCodeButton => 'Generate one-time reset code';

  @override
  String get yourConsentLogTitle => 'Your consent log';

  @override
  String get yourConsentLogSubtitle =>
      'Append-only record of consent actions recorded under your parent account.';

  @override
  String get noConsentLogYet =>
      'No consent changes have been recorded from your account yet.';

  @override
  String get captureChannelOffline => 'School office form';

  @override
  String get captureChannelMobile => 'Mobile app';

  @override
  String get captureChannelWeb => 'Web portal';

  @override
  String get oneTimeResetCodeTitle => 'One-time student reset code';

  @override
  String oneTimeResetCodeBody(String name) {
    return 'Share this code directly with $name so they can choose a new password from Redeem Reset Code. It disappears once you close this box.';
  }

  @override
  String resetSlipExpiryInfo(String expires, int count) {
    return 'Expires $expires · Active student sessions closed ($count).';
  }

  @override
  String get doneClearCodeButton => 'Done, clear code';

  @override
  String get studentIdentityTitle => 'Student Identity';

  @override
  String get studentNameLabel => 'Student name';

  @override
  String get myAttendanceCardTitle => 'My attendance';

  @override
  String get couldNotLoadAttendanceTitle => 'Could not load attendance';

  @override
  String get noMarksThisMonth => 'No attendance marks recorded yet this month.';

  @override
  String get viewAttendanceButton => 'View Attendance';

  @override
  String get myAttendanceScreenTitle => 'My Attendance';

  @override
  String get myAttendanceScreenSubtitle =>
      'Daily attendance record (up to 93 days per range)';

  @override
  String get unmarkedDaysNote =>
      'Unmarked school days are listed as Not marked rather than Absent.';

  @override
  String get parentalConsentGateTitle => 'Parental consent required';

  @override
  String get parentalConsentGateTodayBody =>
      'Student portal access is currently paused because parental data processing consent is missing or withdrawn. Ask your parent or school office to enable it.';

  @override
  String get parentalConsentGateAttendanceBody =>
      'Parental data processing consent is missing or withdrawn. Ask your parent or school office to enable consent before accessing attendance.';

  @override
  String get returnToSignInButton => 'Return to sign in';

  @override
  String get unavailableValue => 'Unavailable';

  @override
  String get syllabusPlanTitle => 'Syllabus Plan';

  @override
  String get syllabusPlanSubtitle =>
      'Track chapters, mark lessons taught, and inspect calendar shifts';

  @override
  String get subjectSyllabusShortcut => 'Subject Syllabus';

  @override
  String get markTaughtTodayButton => 'Mark Taught Today';

  @override
  String get lessonTaughtStatus => 'Taught';

  @override
  String get lessonPlannedStatus => 'Planned';

  @override
  String get lessonShiftedStatus => 'Shifted';

  @override
  String get lessonInProgressStatus => 'In Progress';

  @override
  String shiftPendingBadge(int days) {
    return '+$days days pending approval';
  }

  @override
  String shiftApprovedBadge(int days) {
    return 'Shifted +$days days';
  }

  @override
  String get noSyllabusYet =>
      'No syllabus chapters added for this section yet.';

  @override
  String get openLessonPageButton => 'Lesson Page';

  @override
  String get allSubjectsOption => 'All Subjects';

  @override
  String get lessonPageTitle => 'Lesson Page';

  @override
  String get lessonNotesTitle => 'Lesson Summary Notes';

  @override
  String get lessonNotesHint =>
      'Write simple notes that help students revise this lesson...';

  @override
  String get shareNotesWithStudentsLabel =>
      'Share summary notes with students and parents';

  @override
  String get saveNotesButton => 'Save Notes';

  @override
  String get notesSavedSuccess => 'Lesson notes saved.';

  @override
  String get topicMarkedTaughtSuccess => 'Lesson marked taught today.';

  @override
  String get draftAiSummaryButton => 'Draft Summary with Assistant';

  @override
  String get draftingSummaryLabel => 'Drafting summary...';

  @override
  String get aiSummaryDraftTitle => 'Suggested Lesson Summary Draft';

  @override
  String get aiSummaryDraftDisclaimer =>
      'Review and edit before sharing with students.';

  @override
  String get applySummaryToNotesButton => 'Use Draft in Notes';

  @override
  String get learningResourcesSectionTitle => 'Curated Learning Resources';

  @override
  String get approveResourceButton => 'Approve';

  @override
  String get skipResourceButton => 'Skip';

  @override
  String get resourceApprovedStatus => 'Approved';

  @override
  String get resourceSuggestedStatus => 'Suggested';

  @override
  String get resourceSkippedStatus => 'Skipped';

  @override
  String get noResourcesForChapter =>
      'No resources attached to this chapter yet.';

  @override
  String get studentPulseTitle => 'Student Comprehension Pulse';

  @override
  String get learningResourcesTitle => 'Learning Resources';

  @override
  String get learningResourcesSubtitle =>
      'Teacher-approved videos, notes, and guides';

  @override
  String get teacherApprovedBadge => 'Teacher Approved';

  @override
  String get noApprovedResourcesYet =>
      'No approved resources shared for your section yet.';

  @override
  String get sharedLessonSummariesTitle => 'Shared Lesson Summaries';

  @override
  String get lessonCheckTitle => 'Lesson Check';

  @override
  String get lessonCheckPrompt => 'How clear was this topic for you?';

  @override
  String get understandingUnderstood => 'Yes, I understood clearly';

  @override
  String get understandingPartly => 'Partly, need 1 example';

  @override
  String get understandingNeedsHelp => 'Need help with this topic';

  @override
  String get trickyNoteLabel => 'Optional note for your teacher';

  @override
  String get trickyNoteHint => 'Share one part that felt tricky...';

  @override
  String get submitLessonCheckButton => 'Save Lesson Check';

  @override
  String get lessonCheckSavedSuccess =>
      'Your response was saved for your teacher.';

  @override
  String get checkUnderstandingButton => 'Check Understanding';

  @override
  String get openLearningResourcesButton => 'Open Learning Resources';

  @override
  String get parentalConsentGateResourcesBody =>
      'Parental data processing consent is missing or withdrawn. Ask your parent or school office to enable consent before accessing learning resources.';

  @override
  String get homeworkTitle => 'Homework';

  @override
  String get homeworkAndSubmissionsTitle => 'Homework & Submissions';

  @override
  String get createHomeworkButton => 'New Homework';

  @override
  String get homeworkTitleLabel => 'Homework title';

  @override
  String get homeworkInstructionsLabel => 'Instructions for students';

  @override
  String get maxMarksLabel => 'Maximum marks (optional)';

  @override
  String get homeworkStatusPublished => 'Published';

  @override
  String get homeworkStatusDraft => 'Draft';

  @override
  String get homeworkStatusClosed => 'Closed';

  @override
  String get submissionsLabel => 'Submissions';

  @override
  String get pendingStatusLabel => 'Pending';

  @override
  String get submittedStatusLabel => 'Submitted';

  @override
  String get lateStatusLabel => 'Late';

  @override
  String get gradedStatusLabel => 'Graded';

  @override
  String get needsRedoStatusLabel => 'Needs Redo';

  @override
  String get sendReminderButton => 'Send Gentle Reminder';

  @override
  String get reminderSentSuccess => 'Reminder recorded for student.';

  @override
  String get gradeSubmissionButton => 'Grade';

  @override
  String get scoreLabel => 'Score';

  @override
  String get feedbackLabel => 'Feedback for student';

  @override
  String get saveGradeButton => 'Save Grade';

  @override
  String get noHomeworkForSection =>
      'No homework tasks created for this section yet.';

  @override
  String get studentDoubtsTitle => 'Student Doubts';

  @override
  String get draftAiReplyButton => 'Draft Reply Suggestion';

  @override
  String get draftingReplyLabel => 'Drafting suggestion...';

  @override
  String get aiReplyDraftTitle => 'Teacher-Only Reply Suggestion';

  @override
  String get aiReplyDraftDisclaimer =>
      'Students never see this draft until you review, edit, and send it.';

  @override
  String get useDraftReplyButton => 'Copy Draft into Reply';

  @override
  String get sendVerifiedReplyButton => 'Send Verified Reply';

  @override
  String get markResolvedButton => 'Mark Resolved';

  @override
  String get teacherReplyHint =>
      'Write your clear explanation for the student...';

  @override
  String get doubtStatusOpen => 'Open';

  @override
  String get doubtStatusAnswered => 'Answered';

  @override
  String get doubtStatusResolved => 'Resolved';

  @override
  String get noDoubtsInQueue => 'No student doubts match your current filter.';

  @override
  String get submitHomeworkTitle => 'Submit Homework';

  @override
  String get myHomeworkTitle => 'My Homework';

  @override
  String get yourAnswerLabel => 'Your answer or summary';

  @override
  String get yourAnswerHint =>
      'Write what you solved or add notes for your teacher...';

  @override
  String get submitWorkButton => 'Submit Homework';

  @override
  String get attachFileButton => 'Attach Photo or PDF';

  @override
  String get overdueBadge => 'Past due';

  @override
  String get askDoubtTitle => 'Ask a Doubt';

  @override
  String get myDoubtsTitle => 'My Doubts';

  @override
  String get newQuestionButton => 'Ask Question';

  @override
  String get selectSubjectLabel => 'Subject';

  @override
  String get questionTitleLabel => 'Short question title';

  @override
  String get questionDetailsLabel => 'Describe what felt confusing';

  @override
  String get sendQuestionButton => 'Send Question to Teacher';

  @override
  String get followUpHint => 'Write a follow-up question...';

  @override
  String get sendFollowUpButton => 'Send Follow-Up';

  @override
  String get doubtAnswerPendingHint =>
      'Your question has been sent directly to your subject teacher.';

  @override
  String get noHomeworkAssignedYet =>
      'No homework assigned to your section yet.';

  @override
  String get noDoubtsAskedYet => 'You have not asked any doubts yet.';

  @override
  String get parentalConsentGateHomeworkBody =>
      'Parental data processing consent is missing or withdrawn. Ask your parent or school office to enable consent before accessing homework.';

  @override
  String get parentalConsentGateDoubtsBody =>
      'Parental data processing consent is missing or withdrawn. Ask your parent or school office to enable consent before asking doubts.';

  @override
  String get homeworkAndQuizTitle => 'Homework & Quiz';

  @override
  String get childHomeworkProgressTitle => 'Homework Progress';

  @override
  String get childDoubtsSummaryTitle => 'Academic Doubts Summary';

  @override
  String get quizzesComingSoonNotice =>
      'Daily quizzes and marks entry will unlock in the upcoming assessment release.';

  @override
  String get noChildHomeworkYet => 'No homework published for your child yet.';

  @override
  String get openDoubtsCountLabel => 'Open';

  @override
  String get answeredDoubtsCountLabel => 'Answered';

  @override
  String get resolvedDoubtsCountLabel => 'Resolved';

  @override
  String get questionPaperBuilderTitle => 'Question Paper Builder';

  @override
  String get generatePaperDraftButton => 'Generate Paper Draft';

  @override
  String get easyMarksLabel => 'Easy marks';

  @override
  String get mediumMarksLabel => 'Medium marks';

  @override
  String get hardMarksLabel => 'Hard marks';

  @override
  String get shuffleQuestionsButton => 'Shuffle Order';

  @override
  String get submitForApprovalButton => 'Submit for Approval';

  @override
  String get verifyQuestionButton => 'Verify';

  @override
  String get verifiedBadge => 'Verified';

  @override
  String get needsReviewBadge => 'Needs review';

  @override
  String get paperSubmittedSuccess => 'Question paper submitted for approval.';

  @override
  String get noQuestionPapersYet =>
      'No question papers drafted for this section yet.';

  @override
  String get enterMarksTitle => 'Enter Marks';

  @override
  String get newAssessmentButton => 'New Assessment';

  @override
  String get assessmentTitleLabel => 'Assessment title';

  @override
  String get termLabelText => 'Term (e.g. Term 1)';

  @override
  String get maxMarksShortLabel => 'Maximum marks';

  @override
  String get passMarksLabel => 'Passing marks';

  @override
  String get saveDraftMarksButton => 'Save Draft Marks';

  @override
  String get publishMarksButton => 'Publish Marks';

  @override
  String get marksSavedSuccess => 'Draft marks saved successfully.';

  @override
  String get marksPublishedSuccess =>
      'Marks published for students and parents.';

  @override
  String get marksConflictBanner =>
      'Marks were updated by another teacher. Review the latest roster before saving again.';

  @override
  String get notEnteredBand => 'Not entered';

  @override
  String get passBand => 'Pass';

  @override
  String get needsHelpBand => 'Needs practice';

  @override
  String get markAbsentShort => 'Absent';

  @override
  String get noAssessmentsYet => 'No assessments created for this section yet.';

  @override
  String get dailyLessonQuizAction => 'Daily Lesson Quiz';

  @override
  String get dailyQuizTitle => 'Daily Quiz';

  @override
  String get startQuizButton => 'Start Quiz';

  @override
  String get viewQuizScoreButton => 'View Score';

  @override
  String questionProgressLabel(int current, int total) {
    return 'Question $current of $total';
  }

  @override
  String get nextQuestionButton => 'Next Question';

  @override
  String get previousQuestionButton => 'Previous';

  @override
  String get submitQuizButton => 'Submit Quiz';

  @override
  String quizScoreHeadline(String score, String maxScore, int percent) {
    return 'Score: $score / $maxScore ($percent%)';
  }

  @override
  String get answerExplanationLabel => 'Explanation';

  @override
  String get correctAnswerLabel => 'Correct answer';

  @override
  String get noQuizzesPublishedYet =>
      'No published quizzes for your section right now.';

  @override
  String get parentalConsentGateQuizBody =>
      'Parental data processing consent is missing or withdrawn. Ask your parent or school office to enable consent before taking quizzes.';

  @override
  String get resultsTitle => 'Results';

  @override
  String get overallPercentageLabel => 'Overall percentage';

  @override
  String get strongBandLabel => 'Strong';

  @override
  String get onTrackBandLabel => 'On track';

  @override
  String get nextFocusSectionTitle => 'Next Focus Practice';

  @override
  String get noResultsPublishedYet =>
      'No term results have been published yet.';

  @override
  String get studyModeTitle => 'Study Mode';

  @override
  String get focusTimerTitle => '25-Minute Focus Timer';

  @override
  String get startFocusButton => 'Start Focus';

  @override
  String get pauseTimerButton => 'Pause';

  @override
  String get resetTimerButton => 'Reset';

  @override
  String get hydrationReminderNotice =>
      'Time for a quick water and stretch break before your next round.';

  @override
  String get taskImWorkingOnLabel => 'What task are you working on?';

  @override
  String get taskImWorkingOnHint => 'e.g. Solving linear word problems';

  @override
  String get askSocraticHintButton => 'Get Study Hint';

  @override
  String get studyHintPausedNotice =>
      'Guided study hints are currently turned off by your school.';

  @override
  String get parentalConsentGateStudyHintBody =>
      'Guided study hints require active parental data processing consent.';

  @override
  String get howYouCanHelpAtHomeTitle => 'How You Can Help at Home';

  @override
  String get reportCardTitle => 'Report Card';

  @override
  String get childQuizProgressTitle => 'Daily Quiz Progress';

  @override
  String get weeklyAverageLabel => 'Weekly average';

  @override
  String get quizzesAttemptedLabel => 'Attempted';

  @override
  String get latestQuizScoreLabel => 'Latest quiz';

  @override
  String get messageTeacherHintButton => 'View Homework & Doubts';

  @override
  String get feesAndReceiptsTitle => 'Fees & Receipts';

  @override
  String get totalDueLabel => 'Total due';

  @override
  String get totalPaidLabel => 'Paid this year';

  @override
  String get manualPaymentNoticeTitle => 'Offline counter & UPI instructions';

  @override
  String get viewReceiptButton => 'View Receipt';

  @override
  String get receiptNumberLabel => 'Receipt number';

  @override
  String get paymentModeLabel => 'Payment mode';

  @override
  String get recordedByLabel => 'Recorded by';

  @override
  String get noInvoicesYet => 'No fee invoices issued for this child yet.';

  @override
  String get parentalConsentGateFeesBody =>
      'Parental data processing consent is missing or withdrawn. Grant consent before viewing child fee records.';

  @override
  String get raiseConcernTitle => 'Raise & Track Concern';

  @override
  String get raiseConcernButton => 'Raise Concern';

  @override
  String get concernSubjectLabel => 'Subject';

  @override
  String get concernMessageLabel => 'Describe your concern';

  @override
  String get attachPhotoImageButton => 'Attach Image (PNG/JPEG)';

  @override
  String get concernSubmittedSuccess =>
      'Concern ticket raised. The school team has received it.';

  @override
  String get noConcernsYet => 'No concerns raised for this child yet.';

  @override
  String get parentalConsentGateConcernsBody =>
      'Parental data processing consent is missing or withdrawn. Grant consent before raising or viewing concerns.';

  @override
  String get translateNoteButton => 'Translate';

  @override
  String get showOriginalNoteButton => 'Show original';

  @override
  String get slaDelayedBadge => 'SLA Delayed';

  @override
  String get trustDashboardTitle => 'Trust Dashboard';

  @override
  String get promisesMetLabel => 'School service promises';

  @override
  String get noTrustSlasYet => 'No Trust SLA commitments configured yet.';

  @override
  String get statusMetBadge => 'Met';

  @override
  String get statusDelayedBadge => 'Delayed';

  @override
  String get statusNoDataBadge => 'No activity yet';

  @override
  String get assignedConcernsTitle => 'Assigned Concerns & Trust SLAs';

  @override
  String get respondConcernButton => 'Respond / Update';

  @override
  String get resolutionSummaryLabel => 'Resolution summary';

  @override
  String get platinumPassEyebrow => 'PLATINUM STUDENT PASS';

  @override
  String get inspectPassButton => 'Inspect card';

  @override
  String get resetPassViewButton => 'Reset tilt';

  @override
  String get verifiedStudentIdBadge => 'Verified Identity';

  @override
  String get aiDraftReviewBadge => 'AI Draft · Review Required';

  @override
  String get deterministicLedgerBadge => 'Verified Ledger';

  @override
  String get allIndiaBoardTag => 'All-Board Accredited';

  @override
  String get conceptMindMapsTitle => 'Concept Mind Maps';

  @override
  String get noMindMapsYet =>
      'No teacher-verified concept mind maps have been released for your section yet.';

  @override
  String get tapConceptNodeHint =>
      'Tap any concept card below to explore connections and revision notes.';

  @override
  String get verifiedForStudyBadge => 'Verified for Study';

  @override
  String get practiceModelPapersTitle => 'Practice Model Papers';

  @override
  String get noModelPapersYet =>
      'No teacher-verified prediction practice papers are available yet.';

  @override
  String get startPracticeButton => 'Start Practice';

  @override
  String get submitPracticeButton => 'Submit Practice Paper';

  @override
  String get predictedWeightageTitle => 'Predicted Chapter Weightage';

  @override
  String get timeRemainingLabel => 'Time left';

  @override
  String get answerKeyAfterSubmitHint =>
      'Answers and explanations unlock strictly after submitting this practice paper.';

  @override
  String practiceScoreHeadline(int earned, int total, int percent) {
    return 'Practice Score: $earned / $total ($percent%)';
  }
}
