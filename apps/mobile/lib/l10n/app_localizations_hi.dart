// ignore: unused_import
import 'package:intl/intl.dart' as intl;

import 'app_localizations.dart';

// ignore_for_file: type=lint

/// The translations for Hindi (`hi`).
class AppLocalizationsHi extends AppLocalizations {
  AppLocalizationsHi([String locale = 'hi']) : super(locale);

  @override
  String get appTitle => 'विद्यासेतु';

  @override
  String get brandTagline => 'विश्वसनीय विद्यालय पोर्टल';

  @override
  String get loginTitle => 'विद्यासेतु में साइन इन करें';

  @override
  String get loginSubtitle =>
      'अपनी भूमिका चुनें और विद्यालय का विवरण दर्ज करें।';

  @override
  String get roleLabel => 'भूमिका';

  @override
  String get roleTeacher => 'शिक्षक';

  @override
  String get roleParent => 'अभिभावक';

  @override
  String get roleStudent => 'विद्यार्थी';

  @override
  String get adminWebRedirectNote =>
      'विद्यालय या प्लेटफ़ॉर्म प्रशासक हैं? कृपया वेब पोर्टल पर साइन इन करें।';

  @override
  String get schoolCodeLabel => 'विद्यालय कोड';

  @override
  String get schoolCodeHint => 'उदा. SUNRISE';

  @override
  String get identifierTypeEmail => 'ईमेल';

  @override
  String get identifierTypePhone => 'फ़ोन';

  @override
  String get emailAddressLabel => 'ईमेल पता';

  @override
  String get phoneNumberLabel => 'फ़ोन नंबर';

  @override
  String get phoneNumberHint => 'उदा. +919876543210';

  @override
  String get admissionNumberLabel => 'प्रवेश संख्या';

  @override
  String get studentCardCodeLabel => 'विद्यार्थी कार्ड कोड';

  @override
  String get studentCardPasswordHint =>
      'कार्ड कोड आपकी पहचान दिखाता है और साइन इन के लिए हमेशा पासवर्ड आवश्यक है।';

  @override
  String get passwordLabel => 'पासवर्ड';

  @override
  String get confirmPasswordLabel => 'पासवर्ड की पुष्टि करें';

  @override
  String get signInButton => 'साइन इन करें';

  @override
  String get signingInButton => 'साइन इन हो रहा है...';

  @override
  String get sessionNoticeTitle => 'सत्र सूचना';

  @override
  String get signInFailedTitle => 'साइन इन विफल रहा';

  @override
  String get signInConnectionError =>
      'साइन-इन सेवा से संपर्क नहीं हो सका। इंटरनेट जांचें और फिर प्रयास करें।';

  @override
  String get activateStudentLink => 'विद्यार्थी खाता सक्रिय करें';

  @override
  String get acceptInviteLink => 'क्या आपके पास निमंत्रण टोकन है?';

  @override
  String get forgotPasswordLink => 'पासवर्ड भूल गए?';

  @override
  String get redeemAssistedResetLink => 'अभिभावक या विद्यालय रीसेट कोड है?';

  @override
  String get acceptInviteTitle => 'निमंत्रण स्वीकार करें';

  @override
  String get acceptInviteSubtitle =>
      'अपना खाता सक्रिय करने के लिए ईमेल पर प्राप्त टोकन दर्ज करें।';

  @override
  String get inviteTokenLabel => 'निमंत्रण टोकन';

  @override
  String get fullNameLabel => 'पूरा नाम';

  @override
  String get fullNameTeacherParentHelper =>
      'शिक्षक और अभिभावक खातों के लिए आवश्यक।';

  @override
  String get acceptInviteButton => 'निमंत्रण स्वीकार करें';

  @override
  String get inviteSuccessTitle => 'खाता सक्रिय हो गया';

  @override
  String get inviteSuccessBody =>
      'आपका खाता सक्रिय है। अब आप अपने पासवर्ड से साइन इन कर सकते हैं।';

  @override
  String get activateStudentTitle => 'विद्यार्थी खाता सक्रिय करें';

  @override
  String get activateStudentSubtitle =>
      'अपना विद्यालय या कार्ड कोड और विद्यालय से मिला 8-अक्षर सक्रियण कोड दर्ज करें।';

  @override
  String get activationCodeLabel => 'सक्रियण कोड';

  @override
  String get activateStudentButton => 'खाता सक्रिय करें';

  @override
  String get activationSuccessTitle => 'विद्यार्थी खाता सक्रिय है';

  @override
  String get activationSuccessBody =>
      'अब आप अपनी प्रवेश संख्या या कार्ड कोड और पासवर्ड से साइन इन कर सकते हैं।';

  @override
  String get forgotPasswordTitle => 'पासवर्ड भूल गए';

  @override
  String get forgotPasswordSubtitle =>
      'अपने सत्यापित विद्यालय ईमेल पर पासवर्ड रीसेट लिंक भेजने का अनुरोध करें।';

  @override
  String get sendResetLinkButton => 'रीसेट निर्देश भेजें';

  @override
  String get alreadyHaveResetTokenLink => 'क्या ईमेल रीसेट टोकन पहले से है?';

  @override
  String get studentNoEmailResetHint =>
      'जिन विद्यार्थियों का ईमेल सत्यापित नहीं है वे अभिभावक या विद्यालय कार्यालय से छोटा रीसेट कोड ले सकते हैं।';

  @override
  String get resetPasswordTitle => 'नया पासवर्ड सेट करें';

  @override
  String get resetPasswordSubtitle =>
      'अपने ईमेल से प्राप्त रीसेट टोकन डालें और एक मजबूत पासवर्ड चुनें।';

  @override
  String get resetTokenLabel => 'रीसेट टोकन';

  @override
  String get updatePasswordButton => 'पासवर्ड अपडेट करें';

  @override
  String get redeemResetTitle => 'विद्यार्थी रीसेट कोड उपयोग करें';

  @override
  String get redeemResetSubtitle =>
      'अपने अभिभावक या विद्यालय कार्यालय द्वारा दिया गया 8-अक्षर कोड दर्ज करें (2 घंटे तक मान्य)।';

  @override
  String get resetCodeLabel => '8-अक्षर रीसेट कोड';

  @override
  String get backToSignIn => 'साइन इन पर वापस जाएं';

  @override
  String get accountTabLabel => 'खाता';

  @override
  String get homeTabLabel => 'होम';

  @override
  String get todayTabLabel => 'आज';

  @override
  String get attendanceTabLabel => 'उपस्थिति';

  @override
  String get consentsTabLabel => 'सहमति';

  @override
  String get wrongPortalTitle => 'वेब पोर्टल का उपयोग करें';

  @override
  String get wrongPortalMessage =>
      'यह मोबाइल ऐप शिक्षकों, अभिभावकों और विद्यार्थियों के लिए है। विद्यालय या प्लेटफ़ॉर्म प्रशासन के लिए कृपया विद्यासेतु वेब पोर्टल पर साइन इन करें।';

  @override
  String get consentLockedTitle => 'अभिभावक सहमति आवश्यक है';

  @override
  String get consentLockedMessage =>
      'विद्यार्थी पोर्टल उपयोग करने के लिए अभिभावक की सक्रिय डेटा-प्रसंस्करण सहमति आवश्यक है। फिर से साइन इन करने से पहले अपने अभिभावक या विद्यालय कार्यालय से सहमति चालू करने को कहें।';

  @override
  String get signOutButton => 'साइन आउट करें';

  @override
  String get signOutEverywhereButton => 'सभी डिवाइस से साइन आउट करें';

  @override
  String get signOutEverywhereConfirmTitle => 'सभी जगह से साइन आउट करें?';

  @override
  String get signOutEverywhereConfirmBody =>
      'सभी डिवाइस पर सक्रिय सभी सत्र तुरंत बंद हो जाएंगे और दोबारा साइन इन करना होगा।';

  @override
  String get cancelButton => 'रद्द करें';

  @override
  String get retryButton => 'फिर प्रयास करें';

  @override
  String get languageLabel => 'भाषा';

  @override
  String get languageHint => 'अपनी पसंदीदा भाषा चुनें।';

  @override
  String get schoolDetailLabel => 'विद्यालय';

  @override
  String get emailDetailLabel => 'ईमेल';

  @override
  String get phoneDetailLabel => 'फ़ोन';

  @override
  String get admissionNumberDetailLabel => 'प्रवेश संख्या';

  @override
  String get cardCodeDetailLabel => 'कार्ड कोड';

  @override
  String get userRoleFallback => 'उपयोगकर्ता';

  @override
  String helloGreeting(String name) {
    return 'नमस्ते, $name';
  }

  @override
  String welcomeStudentGreeting(String name) {
    return 'स्वागत है, $name';
  }

  @override
  String familyPortalForSchool(String school) {
    return '$school · अभिभावक पोर्टल';
  }

  @override
  String get familyPortalFallback => 'अभिभावक उपस्थिति और सहमति पोर्टल';

  @override
  String studentPortalForSchool(String school) {
    return '$school · विद्यार्थी पोर्टल';
  }

  @override
  String get studentPortalFallback => 'विद्यार्थी उपस्थिति पोर्टल';

  @override
  String switchChildLabel(int count) {
    return 'बच्चा बदलें ($count)';
  }

  @override
  String gradeWithLevel(int level) {
    return 'कक्षा $level';
  }

  @override
  String get relationshipMother => 'माता';

  @override
  String get relationshipFather => 'पिता';

  @override
  String get relationshipGuardian => 'अभिभावक';

  @override
  String get relationshipLegalGuardian => 'कानूनी अभिभावक';

  @override
  String get relationshipGrandparent => 'दादा-दादी / नाना-नानी';

  @override
  String get relationshipDefault => 'अभिभावक';

  @override
  String get loadChildrenErrorTitle => 'जुड़े बच्चों का विवरण लोड नहीं हो सका';

  @override
  String get noLinkedChildrenTitle => 'अभी कोई बच्चा जुड़ा नहीं है';

  @override
  String get noLinkedChildrenBody =>
      'अपने बच्चे को इस अभिभावक खाते से जोड़ने के लिए विद्यालय कार्यालय से संपर्क करें।';

  @override
  String get studentPortalPausedTitle => 'विद्यार्थी पोर्टल उपयोग रुका हुआ है';

  @override
  String get studentPortalPausedBody =>
      'डेटा प्रसंस्करण सहमति नहीं मिली है या वापस ली गई है। उपस्थिति इतिहास यहां दिखाई देता रहेगा, लेकिन विद्यार्थी सक्रियण और आईडी कार्ड स्कैन रुके रहेंगे।';

  @override
  String get cardScanPausedTitle => 'आईडी कार्ड स्कैन सहमति रुकी हुई है';

  @override
  String get cardScanPausedBody =>
      'आईडी कार्ड उपस्थिति स्कैन सहमति अभी बंद है। कक्षा रजिस्टर द्वारा उपस्थिति दर्ज की जा सकती है।';

  @override
  String get reviewConsentsButton => 'सहमति जांचें';

  @override
  String get attendanceOverviewTitle => 'उपस्थिति सारांश';

  @override
  String get fullHistoryButton => 'पूरा इतिहास';

  @override
  String get attendanceUnavailableTitle => 'उपस्थिति उपलब्ध नहीं है';

  @override
  String latestAttendanceLabel(String date) {
    return 'नवीनतम: $date';
  }

  @override
  String get noDailyRecordsInWindow =>
      'चुनी गई अवधि में कोई दैनिक रिकॉर्ड नहीं मिला।';

  @override
  String get studentRecordSafetyTitle => 'विद्यार्थी रिकॉर्ड और सुरक्षा';

  @override
  String get studentAccountLabel => 'विद्यार्थी खाता';

  @override
  String get studentActivatedLabel => 'सक्रिय';

  @override
  String get studentWaitingActivationLabel => 'विद्यार्थी सक्रियण बाकी है';

  @override
  String get manageConsentsResetButton => 'सहमति और पासवर्ड रीसेट प्रबंधन';

  @override
  String get childAttendanceTitle => 'बच्चे की उपस्थिति';

  @override
  String get childAttendanceSubtitle =>
      'दैनिक उपस्थिति इतिहास (एक बार में अधिकतम 93 दिन)';

  @override
  String get dpWithdrawnBannerTitle => 'डेटा प्रसंस्करण सहमति वापस ली गई है';

  @override
  String get dpWithdrawnBannerBody =>
      'पारदर्शिता के लिए जुड़े अभिभावकों को पुराने उपस्थिति रिकॉर्ड दिखाई देते रहेंगे, जबकि विद्यार्थी सक्रियण और आईडी कार्ड स्कैन रुके रहेंगे।';

  @override
  String get unableToUpdateAttendanceTitle =>
      'उपस्थिति विवरण अपडेट नहीं हो सका';

  @override
  String get noLinkedChildAttendanceHint =>
      'उपस्थिति देखने के लिए कोई सक्रिय जुड़ा बच्चा उपलब्ध नहीं है।';

  @override
  String get noAttendanceDaysTitle => 'इस अवधि में कोई उपस्थिति दिन नहीं हैं';

  @override
  String get noAttendanceDaysParentHint =>
      'जिन कार्यदिवसों में उपस्थिति दर्ज नहीं हुई है वे दर्ज नहीं के रूप में दिखेंगे।';

  @override
  String get loadOlderDaysButton => 'पिछले दिन लोड करें';

  @override
  String get attendanceSummaryTitle => 'उपस्थिति सारांश';

  @override
  String daysCountLabel(int count) {
    return '$count दिन';
  }

  @override
  String get statusPresent => 'उपस्थित';

  @override
  String get statusAbsent => 'अनुपस्थित';

  @override
  String get statusLate => 'देरी से';

  @override
  String get statusHalfDay => 'आधा दिन';

  @override
  String get statusExcused => 'स्वीकृत अवकाश';

  @override
  String get statusNotMarked => 'दर्ज नहीं';

  @override
  String get consentPendingBadge => 'सहमति लंबित';

  @override
  String get thisMonthFilter => 'यह महीना';

  @override
  String get last7DaysFilter => 'पिछले 7 दिन';

  @override
  String get last30DaysFilter => 'पिछले 30 दिन';

  @override
  String get last90DaysFilter => 'पिछले 90 दिन';

  @override
  String get customFilterButton => 'कस्टम';

  @override
  String dateRangeHelpText(int days) {
    return 'अधिकतम $days दिन चुनें';
  }

  @override
  String classSectionAcademicSubtitle(
    String className,
    String sectionName,
    String yearName,
  ) {
    return '$className · अनुभाग $sectionName ($yearName)';
  }

  @override
  String get captureModeRoster => 'रजिस्टर';

  @override
  String get captureModeCardScan => 'कार्ड स्कैन';

  @override
  String editedAtLabel(String time) {
    return 'संशोधित $time';
  }

  @override
  String get editedPlainLabel => 'संशोधित';

  @override
  String get consentsAccessTitle => 'सहमति और पहुंच';

  @override
  String get consentsAccessSubtitle =>
      'अनुमतियां और विद्यार्थी का एक-बारगी पासवर्ड रीसेट प्रबंधित करें';

  @override
  String get consentUpdatedTitle => 'सहमति अपडेट की गई';

  @override
  String get consentUpdateFailedTitle => 'सहमति अपडेट विफल रहा';

  @override
  String get noLinkedChildConsentsHint =>
      'सहमति प्रबंधन के लिए कोई सक्रिय जुड़ा बच्चा उपलब्ध नहीं है।';

  @override
  String get parentalRevocationBannerTitle =>
      'अभिभावक द्वारा सहमति वापसी सुरक्षित है';

  @override
  String get parentalRevocationBannerBody =>
      'यदि कोई सक्रिय अभिभावक स्वयं सहमति वापस लेता है, तो उस अभिभावक द्वारा फिर से सहमति देने तक पहुंच रुकी रहेगी। विद्यालय कार्यालय का कागज़ी फ़ॉर्म इसे बदल नहीं सकता।';

  @override
  String get consentTypeDataProcessing => 'पोर्टल और रिकॉर्ड प्रसंस्करण';

  @override
  String get consentTypeDataProcessingDesc =>
      'विद्यार्थी खाता सक्रिय करने और निरंतर पोर्टल साइन-इन के लिए आवश्यक।';

  @override
  String get consentTypeAttendanceCard => 'आईडी कार्ड उपस्थिति स्कैन';

  @override
  String get consentTypeAttendanceCardDesc =>
      'शिक्षकों को स्कूल प्रवेश पर विद्यार्थी कार्ड कोड स्कैन करने की अनुमति देता है। इसके लिए पोर्टल प्रसंस्करण सहमति भी आवश्यक है।';

  @override
  String get consentTypeCommunications => 'विद्यालय सूचनाएं';

  @override
  String get consentTypeCommunicationsDesc =>
      'विद्यालय की ओर से वैकल्पिक सूचनाएं और उपस्थिति संदेश।';

  @override
  String get consentStatusGranted => 'अनुमत';

  @override
  String get consentStatusWithdrawn => 'वापस ली गई';

  @override
  String get consentStatusPending => 'लंबित';

  @override
  String get withdrawButton => 'वापस लें';

  @override
  String get grantConsentButton => 'सहमति दें';

  @override
  String get withdrawDpDialogTitle => 'डेटा प्रसंस्करण सहमति वापस लें?';

  @override
  String get withdrawDpDialogBody =>
      'इससे आपका बच्चा तुरंत विद्यार्थी ऐप से साइन आउट हो जाएगा और आईडी कार्ड उपस्थिति स्कैन रुक जाएंगे। केवल जुड़ा अभिभावक ही इसे फिर चालू कर सकता है।';

  @override
  String get keepConsentButton => 'सहमति रखें';

  @override
  String get resetStudentPasswordTitle => 'विद्यार्थी पासवर्ड रीसेट करें';

  @override
  String get resetStudentPasswordReadyDesc =>
      '2 घंटे के लिए मान्य 8-अक्षर का एक-बारगी कोड बनाएं। कोड बनाते ही विद्यार्थी के सभी मौजूदा सत्र साइन आउट हो जाते हैं।';

  @override
  String get resetStudentPasswordPendingDesc =>
      'पासवर्ड रीसेट कोड जारी करने से पहले विद्यार्थी खाता सक्रिय होना आवश्यक है।';

  @override
  String get resetCodeErrorTitle => 'रीसेट कोड नहीं बन सका';

  @override
  String get creatingCodeLabel => 'कोड बन रहा है...';

  @override
  String get generateResetCodeButton => 'एक-बारगी रीसेट कोड बनाएं';

  @override
  String get yourConsentLogTitle => 'आपका सहमति लॉग';

  @override
  String get yourConsentLogSubtitle =>
      'आपके अभिभावक खाते से दर्ज सहमति बदलावों का स्थायी रिकॉर्ड।';

  @override
  String get noConsentLogYet =>
      'आपके खाते से अभी तक कोई सहमति परिवर्तन दर्ज नहीं हुआ है।';

  @override
  String get captureChannelOffline => 'विद्यालय कार्यालय फ़ॉर्म';

  @override
  String get captureChannelMobile => 'मोबाइल ऐप';

  @override
  String get captureChannelWeb => 'वेब पोर्टल';

  @override
  String get oneTimeResetCodeTitle => 'एक-बारगी विद्यार्थी रीसेट कोड';

  @override
  String oneTimeResetCodeBody(String name) {
    return 'यह कोड सीधे $name के साथ साझा करें ताकि वे रीसेट कोड विकल्प से नया पासवर्ड सेट कर सकें। यह बॉक्स बंद करते ही कोड हट जाएगा।';
  }

  @override
  String resetSlipExpiryInfo(String expires, int count) {
    return 'समाप्ति $expires · सक्रिय विद्यार्थी सत्र बंद किए गए ($count)।';
  }

  @override
  String get doneClearCodeButton => 'हो गया, कोड हटाएं';

  @override
  String get studentIdentityTitle => 'विद्यार्थी पहचान';

  @override
  String get studentNameLabel => 'विद्यार्थी का नाम';

  @override
  String get myAttendanceCardTitle => 'मेरी उपस्थिति';

  @override
  String get couldNotLoadAttendanceTitle => 'उपस्थिति लोड नहीं हो सकी';

  @override
  String get noMarksThisMonth =>
      'इस महीने अभी तक कोई उपस्थिति दर्ज नहीं हुई है।';

  @override
  String get viewAttendanceButton => 'उपस्थिति देखें';

  @override
  String get myAttendanceScreenTitle => 'मेरी उपस्थिति';

  @override
  String get myAttendanceScreenSubtitle =>
      'दैनिक उपस्थिति रिकॉर्ड (एक बार में अधिकतम 93 दिन)';

  @override
  String get unmarkedDaysNote =>
      'बिना दर्ज कार्यदिवस अनुपस्थित के बजाय दर्ज नहीं के रूप में दिखाए जाते हैं।';

  @override
  String get parentalConsentGateTitle => 'अभिभावक सहमति आवश्यक है';

  @override
  String get parentalConsentGateTodayBody =>
      'अभिभावक की डेटा प्रसंस्करण सहमति न होने या वापस लिए जाने के कारण विद्यार्थी पोर्टल अभी रुका हुआ है। इसे चालू करने के लिए अभिभावक या विद्यालय कार्यालय से कहें।';

  @override
  String get parentalConsentGateAttendanceBody =>
      'अभिभावक की डेटा प्रसंस्करण सहमति न होने या वापस लिए जाने के कारण उपस्थिति दिखाई नहीं जा सकती। पहले सहमति चालू करवाएं।';

  @override
  String get returnToSignInButton => 'साइन इन पर लौटें';

  @override
  String get unavailableValue => 'उपलब्ध नहीं';

  @override
  String get syllabusPlanTitle => 'पाठ्यक्रम योजना';

  @override
  String get syllabusPlanSubtitle =>
      'अध्याय प्रगति देखें, पढ़ाए गए पाठ दर्ज करें और कैलेंडर बदलाव जांचें';

  @override
  String get subjectSyllabusShortcut => 'विषय पाठ्यक्रम';

  @override
  String get markTaughtTodayButton => 'आज पढ़ाया गया दर्ज करें';

  @override
  String get lessonTaughtStatus => 'पढ़ाया गया';

  @override
  String get lessonPlannedStatus => 'योजनाबद्ध';

  @override
  String get lessonShiftedStatus => 'तिथि बदली';

  @override
  String get lessonInProgressStatus => 'प्रगति में';

  @override
  String shiftPendingBadge(int days) {
    return '+$days दिन अनुमोदन लंबित';
  }

  @override
  String shiftApprovedBadge(int days) {
    return '+$days दिन आगे बढ़ाया गया';
  }

  @override
  String get noSyllabusYet =>
      'इस अनुभाग के लिए अभी कोई पाठ्यक्रम अध्याय नहीं जोड़ा गया है।';

  @override
  String get openLessonPageButton => 'पाठ पृष्ठ';

  @override
  String get allSubjectsOption => 'सभी विषय';

  @override
  String get lessonPageTitle => 'पाठ पृष्ठ';

  @override
  String get lessonNotesTitle => 'पाठ सारांश नोट्स';

  @override
  String get lessonNotesHint =>
      'सरल नोट्स लिखें जो विद्यार्थियों को पाठ दोहराने में मदद करें...';

  @override
  String get shareNotesWithStudentsLabel =>
      'विद्यार्थियों और अभिभावकों के साथ सारांश साझा करें';

  @override
  String get saveNotesButton => 'नोट्स सहेजें';

  @override
  String get notesSavedSuccess => 'पाठ नोट्स सहेजे गए।';

  @override
  String get topicMarkedTaughtSuccess =>
      'पाठ आज पढ़ाया गया के रूप में दर्ज हुआ।';

  @override
  String get draftAiSummaryButton => 'सहायक से सारांश ड्राफ्ट बनाएं';

  @override
  String get draftingSummaryLabel => 'सारांश बन रहा है...';

  @override
  String get aiSummaryDraftTitle => 'सुझाया गया पाठ सारांश ड्राफ्ट';

  @override
  String get aiSummaryDraftDisclaimer =>
      'विद्यार्थियों के साथ साझा करने से पहले जांचें और संपादित करें।';

  @override
  String get applySummaryToNotesButton => 'ड्राफ्ट नोट्स में उपयोग करें';

  @override
  String get learningResourcesSectionTitle => 'चुनिंदा अध्ययन संसाधन';

  @override
  String get approveResourceButton => 'स्वीकृत करें';

  @override
  String get skipResourceButton => 'छोड़ें';

  @override
  String get resourceApprovedStatus => 'स्वीकृत';

  @override
  String get resourceSuggestedStatus => 'सुझाया गया';

  @override
  String get resourceSkippedStatus => 'छोड़ा गया';

  @override
  String get noResourcesForChapter =>
      'इस अध्याय में अभी कोई संसाधन नहीं जुड़ा है।';

  @override
  String get studentPulseTitle => 'विद्यार्थी समझ स्थिति';

  @override
  String get learningResourcesTitle => 'अध्ययन संसाधन';

  @override
  String get learningResourcesSubtitle =>
      'शिक्षक-स्वीकृत वीडियो, नोट्स और मार्गदर्शिकाएं';

  @override
  String get teacherApprovedBadge => 'शिक्षक स्वीकृत';

  @override
  String get noApprovedResourcesYet =>
      'आपके अनुभाग के लिए अभी कोई स्वीकृत संसाधन साझा नहीं हुआ है।';

  @override
  String get sharedLessonSummariesTitle => 'साझा पाठ सारांश';

  @override
  String get lessonCheckTitle => 'पाठ जांच';

  @override
  String get lessonCheckPrompt => 'यह विषय आपको कितना स्पष्ट समझ आया?';

  @override
  String get understandingUnderstood => 'हाँ, मुझे स्पष्ट समझ आ गया';

  @override
  String get understandingPartly => 'आंशिक रूप से, एक उदाहरण चाहिए';

  @override
  String get understandingNeedsHelp => 'इस विषय में मदद चाहिए';

  @override
  String get trickyNoteLabel => 'शिक्षक के लिए वैकल्पिक नोट';

  @override
  String get trickyNoteHint => 'कोई कठिन भाग बताएं...';

  @override
  String get submitLessonCheckButton => 'पाठ जांच सहेजें';

  @override
  String get lessonCheckSavedSuccess =>
      'आपकी प्रतिक्रिया शिक्षक के लिए सहेजी गई।';

  @override
  String get checkUnderstandingButton => 'समझ जांचें';

  @override
  String get openLearningResourcesButton => 'अध्ययन संसाधन खोलें';

  @override
  String get parentalConsentGateResourcesBody =>
      'अभिभावक की डेटा प्रसंस्करण सहमति न होने या वापस लिए जाने के कारण अध्ययन संसाधन नहीं खोले जा सकते। पहले सहमति चालू करवाएं।';

  @override
  String get homeworkTitle => 'गृहकार्य';

  @override
  String get homeworkAndSubmissionsTitle => 'गृहकार्य और जमा कार्य';

  @override
  String get createHomeworkButton => 'नया गृहकार्य';

  @override
  String get homeworkTitleLabel => 'गृहकार्य शीर्षक';

  @override
  String get homeworkInstructionsLabel => 'विद्यार्थियों के लिए निर्देश';

  @override
  String get maxMarksLabel => 'अधिकतम अंक (वैकल्पिक)';

  @override
  String get homeworkStatusPublished => 'प्रकाशित';

  @override
  String get homeworkStatusDraft => 'ड्राफ्ट';

  @override
  String get homeworkStatusClosed => 'बंद';

  @override
  String get submissionsLabel => 'जमा कार्य';

  @override
  String get pendingStatusLabel => 'शेष';

  @override
  String get submittedStatusLabel => 'जमा';

  @override
  String get lateStatusLabel => 'विलंबित';

  @override
  String get gradedStatusLabel => 'जांचा गया';

  @override
  String get needsRedoStatusLabel => 'पुनः सुधार आवश्यक';

  @override
  String get sendReminderButton => 'सौम्य अनुस्मारक भेजें';

  @override
  String get reminderSentSuccess =>
      'विद्यार्थी के लिए अनुस्मारक दर्ज किया गया।';

  @override
  String get gradeSubmissionButton => 'अंक दें';

  @override
  String get scoreLabel => 'अंक';

  @override
  String get feedbackLabel => 'विद्यार्थी के लिए प्रतिक्रिया';

  @override
  String get saveGradeButton => 'अंक सहेजें';

  @override
  String get noHomeworkForSection =>
      'इस अनुभाग के लिए अभी कोई गृहकार्य नहीं बनाया गया है।';

  @override
  String get studentDoubtsTitle => 'विद्यार्थी शंका समाधान';

  @override
  String get draftAiReplyButton => 'उत्तर सुझाव तैयार करें';

  @override
  String get draftingReplyLabel => 'सुझाव बन रहा है...';

  @override
  String get aiReplyDraftTitle => 'केवल शिक्षक के लिए उत्तर सुझाव';

  @override
  String get aiReplyDraftDisclaimer =>
      'जब तक आप जांच, संपादन और भेजना न चुनें, विद्यार्थी यह ड्राफ्ट नहीं देख सकते।';

  @override
  String get useDraftReplyButton => 'सुझाव उत्तर में कॉपी करें';

  @override
  String get sendVerifiedReplyButton => 'सत्यापित उत्तर भेजें';

  @override
  String get markResolvedButton => 'हल चिह्नित करें';

  @override
  String get teacherReplyHint => 'विद्यार्थी के लिए स्पष्ट व्याख्या लिखें...';

  @override
  String get doubtStatusOpen => 'खुला';

  @override
  String get doubtStatusAnswered => 'उत्तरित';

  @override
  String get doubtStatusResolved => 'हल हुआ';

  @override
  String get noDoubtsInQueue =>
      'वर्तमान फ़िल्टर में कोई विद्यार्थी शंका नहीं मिली।';

  @override
  String get submitHomeworkTitle => 'गृहकार्य जमा करें';

  @override
  String get myHomeworkTitle => 'मेरा गृहकार्य';

  @override
  String get yourAnswerLabel => 'आपका उत्तर या सारांश';

  @override
  String get yourAnswerHint =>
      'आपने जो हल किया वह लिखें या शिक्षक के लिए नोट जोड़ें...';

  @override
  String get submitWorkButton => 'गृहकार्य जमा करें';

  @override
  String get attachFileButton => 'फ़ोटो या PDF जोड़ें';

  @override
  String get overdueBadge => 'अंतिम तिथि बीत चुकी';

  @override
  String get askDoubtTitle => 'शंका पूछें';

  @override
  String get myDoubtsTitle => 'मेरी शंकाएं';

  @override
  String get newQuestionButton => 'प्रश्न पूछें';

  @override
  String get selectSubjectLabel => 'विषय';

  @override
  String get questionTitleLabel => 'संक्षिप्त प्रश्न शीर्षक';

  @override
  String get questionDetailsLabel => 'बताएं कि क्या समझने में कठिनाई हुई';

  @override
  String get sendQuestionButton => 'शिक्षक को प्रश्न भेजें';

  @override
  String get followUpHint => 'अनुवर्ती प्रश्न लिखें...';

  @override
  String get sendFollowUpButton => 'अनुवर्ती भेजें';

  @override
  String get doubtAnswerPendingHint =>
      'आपका प्रश्न सीधे आपके विषय शिक्षक को भेज दिया गया है।';

  @override
  String get noHomeworkAssignedYet =>
      'आपके अनुभाग को अभी कोई गृहकार्य नहीं दिया गया है।';

  @override
  String get noDoubtsAskedYet => 'आपने अभी कोई शंका नहीं पूछी है।';

  @override
  String get parentalConsentGateHomeworkBody =>
      'अभिभावक की डेटा प्रसंस्करण सहमति न होने या वापस लिए जाने के कारण गृहकार्य नहीं खुल सकता। पहले सहमति चालू करवाएं।';

  @override
  String get parentalConsentGateDoubtsBody =>
      'अभिभावक की डेटा प्रसंस्करण सहमति न होने या वापस लिए जाने के कारण शंकाएं नहीं पूछी जा सकतीं। पहले सहमति चालू करवाएं।';

  @override
  String get homeworkAndQuizTitle => 'गृहकार्य और क्विज़';

  @override
  String get childHomeworkProgressTitle => 'गृहकार्य प्रगति';

  @override
  String get childDoubtsSummaryTitle => 'शैक्षणिक शंका सारांश';

  @override
  String get quizzesComingSoonNotice =>
      'दैनिक क्विज़ और अंक प्रविष्टि आगामी मूल्यांकन अपडेट में उपलब्ध होंगे।';

  @override
  String get noChildHomeworkYet =>
      'आपके बच्चे के लिए अभी कोई गृहकार्य प्रकाशित नहीं है।';

  @override
  String get openDoubtsCountLabel => 'खुले';

  @override
  String get answeredDoubtsCountLabel => 'उत्तरित';

  @override
  String get resolvedDoubtsCountLabel => 'हल हुए';

  @override
  String get questionPaperBuilderTitle => 'प्रश्न पत्र निर्माता';

  @override
  String get generatePaperDraftButton => 'पेपर ड्राफ्ट बनाएं';

  @override
  String get easyMarksLabel => 'सरल अंक';

  @override
  String get mediumMarksLabel => 'मध्यम अंक';

  @override
  String get hardMarksLabel => 'कठिन अंक';

  @override
  String get shuffleQuestionsButton => 'क्रम बदलें';

  @override
  String get submitForApprovalButton => 'अनुमोदन के लिए भेजें';

  @override
  String get verifyQuestionButton => 'सत्यापित करें';

  @override
  String get verifiedBadge => 'सत्यापित';

  @override
  String get needsReviewBadge => 'समीक्षा शेष';

  @override
  String get paperSubmittedSuccess =>
      'प्रश्न पत्र अनुमोदन के लिए भेज दिया गया।';

  @override
  String get noQuestionPapersYet =>
      'इस अनुभाग के लिए अभी कोई प्रश्न पत्र ड्राफ्ट नहीं है।';

  @override
  String get enterMarksTitle => 'अंक दर्ज करें';

  @override
  String get newAssessmentButton => 'नया मूल्यांकन';

  @override
  String get assessmentTitleLabel => 'मूल्यांकन शीर्षक';

  @override
  String get termLabelText => 'सत्र (जैसे Term 1)';

  @override
  String get maxMarksShortLabel => 'अधिकतम अंक';

  @override
  String get passMarksLabel => 'उत्तीर्ण अंक';

  @override
  String get saveDraftMarksButton => 'ड्राफ्ट अंक सहेजें';

  @override
  String get publishMarksButton => 'अंक प्रकाशित करें';

  @override
  String get marksSavedSuccess => 'ड्राफ्ट अंक सफलतापूर्वक सहेजे गए।';

  @override
  String get marksPublishedSuccess =>
      'विद्यार्थियों और अभिभावकों के लिए अंक प्रकाशित किए गए।';

  @override
  String get marksConflictBanner =>
      'किसी अन्य शिक्षक ने अंक अपडेट किए हैं। सहेजने से पहले नवीनतम सूची देखें।';

  @override
  String get notEnteredBand => 'दर्ज नहीं';

  @override
  String get passBand => 'उत्तीर्ण';

  @override
  String get needsHelpBand => 'अभ्यास आवश्यक';

  @override
  String get markAbsentShort => 'अनुपस्थित';

  @override
  String get noAssessmentsYet =>
      'इस अनुभाग के लिए अभी कोई मूल्यांकन नहीं बनाया गया है।';

  @override
  String get dailyLessonQuizAction => 'दैनिक पाठ क्विज़';

  @override
  String get dailyQuizTitle => 'दैनिक क्विज़';

  @override
  String get startQuizButton => 'क्विज़ शुरू करें';

  @override
  String get viewQuizScoreButton => 'अंक देखें';

  @override
  String questionProgressLabel(int current, int total) {
    return 'प्रश्न $current / $total';
  }

  @override
  String get nextQuestionButton => 'अगला प्रश्न';

  @override
  String get previousQuestionButton => 'पिछला';

  @override
  String get submitQuizButton => 'क्विज़ जमा करें';

  @override
  String quizScoreHeadline(String score, String maxScore, int percent) {
    return 'अंक: $score / $maxScore ($percent%)';
  }

  @override
  String get answerExplanationLabel => 'व्याख्या';

  @override
  String get correctAnswerLabel => 'सही उत्तर';

  @override
  String get noQuizzesPublishedYet =>
      'आपके अनुभाग के लिए अभी कोई प्रकाशित क्विज़ नहीं है।';

  @override
  String get parentalConsentGateQuizBody =>
      'अभिभावक की डेटा प्रसंस्करण सहमति न होने या वापस लिए जाने के कारण क्विज़ नहीं खोले जा सकते। पहले सहमति चालू करवाएं।';

  @override
  String get resultsTitle => 'परिणाम';

  @override
  String get overallPercentageLabel => 'कुल प्रतिशत';

  @override
  String get strongBandLabel => 'उत्कृष्ट';

  @override
  String get onTrackBandLabel => 'सही दिशा में';

  @override
  String get nextFocusSectionTitle => 'अगला अभ्यास सुझाव';

  @override
  String get noResultsPublishedYet =>
      'अभी कोई सत्र परिणाम प्रकाशित नहीं हुआ है।';

  @override
  String get studyModeTitle => 'अध्ययन मोड';

  @override
  String get focusTimerTitle => '25-मिनट फोकस टाइमर';

  @override
  String get startFocusButton => 'शुरू करें';

  @override
  String get pauseTimerButton => 'रोकें';

  @override
  String get resetTimerButton => 'रीसेट करें';

  @override
  String get hydrationReminderNotice =>
      'अगले चरण से पहले थोड़ा पानी पिएं और हल्का विश्राम लें।';

  @override
  String get taskImWorkingOnLabel => 'आप किस कार्य का अभ्यास कर रहे हैं?';

  @override
  String get taskImWorkingOnHint => 'जैसे रैखिक समीकरण शब्द प्रश्न';

  @override
  String get askSocraticHintButton => 'अध्ययन संकेत पाएं';

  @override
  String get studyHintPausedNotice =>
      'निर्देशित अध्ययन संकेत अभी आपके विद्यालय द्वारा बंद किए गए हैं।';

  @override
  String get parentalConsentGateStudyHintBody =>
      'निर्देशित अध्ययन संकेतों के लिए अभिभावक की सक्रिय डेटा प्रसंस्करण सहमति आवश्यक है।';

  @override
  String get howYouCanHelpAtHomeTitle => 'घर पर सहायता कैसे करें';

  @override
  String get reportCardTitle => 'रिपोर्ट कार्ड';

  @override
  String get childQuizProgressTitle => 'दैनिक क्विज़ प्रगति';

  @override
  String get weeklyAverageLabel => 'साप्ताहिक औसत';

  @override
  String get quizzesAttemptedLabel => 'पूर्ण किए';

  @override
  String get latestQuizScoreLabel => 'नवीनतम क्विज़';

  @override
  String get messageTeacherHintButton => 'गृहकार्य व शंकाएं देखें';

  @override
  String get feesAndReceiptsTitle => 'शुल्क और रसीदें';

  @override
  String get totalDueLabel => 'कुल देय';

  @override
  String get totalPaidLabel => 'इस वर्ष भुगतान';

  @override
  String get manualPaymentNoticeTitle => 'कार्यालय व यूपीआई भुगतान निर्देश';

  @override
  String get viewReceiptButton => 'रसीद देखें';

  @override
  String get receiptNumberLabel => 'रसीद संख्या';

  @override
  String get paymentModeLabel => 'भुगतान माध्यम';

  @override
  String get recordedByLabel => 'प्रविष्टकर्ता';

  @override
  String get noInvoicesYet =>
      'इस विद्यार्थी के लिए अभी कोई शुल्क चालान जारी नहीं हुआ है।';

  @override
  String get parentalConsentGateFeesBody =>
      'अभिभावक की डेटा प्रसंस्करण सहमति न होने या वापस लिए जाने के कारण शुल्क विवरण नहीं खुल सकता। कृपया पहले सहमति चालू करें।';

  @override
  String get raiseConcernTitle => 'शिकायत दर्ज करें व स्थिति देखें';

  @override
  String get raiseConcernButton => 'नई शिकायत दर्ज करें';

  @override
  String get concernSubjectLabel => 'विषय';

  @override
  String get concernMessageLabel => 'समस्या का विवरण लिखें';

  @override
  String get attachPhotoImageButton => 'फ़ोटो जोड़ें (PNG/JPEG)';

  @override
  String get concernSubmittedSuccess =>
      'आपकी शिकायत दर्ज हो गई है और विद्यालय को भेज दी गई है।';

  @override
  String get noConcernsYet =>
      'इस विद्यार्थी के लिए अभी कोई शिकायत दर्ज नहीं हुई है।';

  @override
  String get parentalConsentGateConcernsBody =>
      'अभिभावक की डेटा प्रसंस्करण सहमति आवश्यक है। पहले सहमति चालू करें।';

  @override
  String get translateNoteButton => 'अनुवाद करें';

  @override
  String get showOriginalNoteButton => 'मूल संदेश देखें';

  @override
  String get slaDelayedBadge => 'समय-सीमा से अधिक';

  @override
  String get trustDashboardTitle => 'भरोसा सेवा डैशबोर्ड';

  @override
  String get promisesMetLabel => 'विद्यालय सेवा वचन स्थिति';

  @override
  String get noTrustSlasYet =>
      'अभी कोई सेवा समय-सीमा लक्ष्य तय नहीं किया गया है।';

  @override
  String get statusMetBadge => 'समय पर';

  @override
  String get statusDelayedBadge => 'विलंबित';

  @override
  String get statusNoDataBadge => 'अभी गतिविधि नहीं';

  @override
  String get assignedConcernsTitle => 'सौंपी गई शिकायतें और सेवा लक्ष्य';

  @override
  String get respondConcernButton => 'उत्तर दें / अपडेट करें';

  @override
  String get resolutionSummaryLabel => 'समाधान सारांश';

  @override
  String get platinumPassEyebrow => 'प्लैटिनम विद्यार्थी पास';

  @override
  String get inspectPassButton => 'कार्ड देखें';

  @override
  String get resetPassViewButton => 'सामान्य दृश्य';

  @override
  String get verifiedStudentIdBadge => 'सत्यापित पहचान';

  @override
  String get aiDraftReviewBadge => 'एआई मसौदा · समीक्षा आवश्यक';

  @override
  String get deterministicLedgerBadge => 'सत्यापित बहीखाता';

  @override
  String get allIndiaBoardTag => 'सभी शिक्षा बोर्ड मान्य';

  @override
  String get conceptMindMapsTitle => 'अवधारणा माइंड मैप';

  @override
  String get noMindMapsYet =>
      'आपके अनुभाग के लिए अभी कोई शिक्षक-सत्यापित माइंड मैप जारी नहीं हुआ है।';

  @override
  String get tapConceptNodeHint =>
      'संबंध और पुनरावृत्ति नोट्स देखने के लिए नीचे किसी भी अवधारणा कार्ड पर टैप करें।';

  @override
  String get verifiedForStudyBadge => 'अध्ययन हेतु सत्यापित';

  @override
  String get practiceModelPapersTitle => 'अभ्यास मॉडल पेपर';

  @override
  String get noModelPapersYet =>
      'अभी कोई शिक्षक-सत्यापित संभावित अभ्यास पेपर उपलब्ध नहीं है।';

  @override
  String get startPracticeButton => 'अभ्यास शुरू करें';

  @override
  String get submitPracticeButton => 'अभ्यास पेपर जमा करें';

  @override
  String get predictedWeightageTitle => 'अनुमानित अध्याय भारांश';

  @override
  String get timeRemainingLabel => 'शेष समय';

  @override
  String get answerKeyAfterSubmitHint =>
      'उत्तर और व्याख्या केवल अभ्यास पेपर जमा करने के बाद दिखाई देंगी।';

  @override
  String practiceScoreHeadline(int earned, int total, int percent) {
    return 'अभ्यास स्कोर: $earned / $total ($percent%)';
  }
}
