// Typed authentication, onboarding, and password recovery models matching FastAPI schemas.

/// User authorization role returned verbatim by `/api/v1/auth/*` endpoints.
enum UserRole {
  superAdmin('SUPER_ADMIN'),
  schoolAdmin('SCHOOL_ADMIN'),
  teacher('TEACHER'),
  parent('PARENT'),
  student('STUDENT'),
  unknown('UNKNOWN');

  const UserRole(this.wireValue);

  /// Backend uppercase string value.
  final String wireValue;

  /// True for roles permitted inside the mobile app.
  bool get isMobileSupported =>
      this == UserRole.teacher || this == UserRole.parent || this == UserRole.student;

  /// True for administrator roles restricted to the web portal.
  bool get isAdminWebOnly =>
      this == UserRole.schoolAdmin || this == UserRole.superAdmin;

  /// Parses an arbitrary server string safely without crashing on unknown future values.
  static UserRole fromWire(String? value) {
    for (final role in UserRole.values) {
      if (role.wireValue == value) {
        return role;
      }
    }
    return UserRole.unknown;
  }
}

/// Login identifier mechanism supported for Teachers and Parents.
enum IdentifierType {
  email('email'),
  phone('phone');

  const IdentifierType(this.wireValue);

  final String wireValue;
}

/// Authenticated user summary embedded in login, refresh, and `/me` responses.
class AuthUser {
  const AuthUser({
    required this.id,
    required this.schoolId,
    required this.role,
    required this.fullName,
    this.email,
    this.phone,
    this.username,
    required this.mustChangePassword,
  });

  final String id;
  final String? schoolId;
  final UserRole role;
  final String fullName;
  final String? email;
  final String? phone;
  final String? username;
  final bool mustChangePassword;

  factory AuthUser.fromJson(Map<String, dynamic> json) {
    return AuthUser(
      id: json['id'] as String,
      schoolId: json['school_id'] as String?,
      role: UserRole.fromWire(json['role'] as String?),
      fullName: json['full_name'] as String,
      email: json['email'] as String?,
      phone: json['phone'] as String?,
      username: json['username'] as String?,
      mustChangePassword: (json['must_change_password'] as bool?) ?? false,
    );
  }
}

/// Tenant school summary embedded in auth responses.
class AuthSchool {
  const AuthSchool({
    required this.id,
    required this.name,
    required this.code,
    required this.status,
  });

  final String id;
  final String name;
  final String code;
  final String status;

  factory AuthSchool.fromJson(Map<String, dynamic> json) {
    return AuthSchool(
      id: json['id'] as String,
      name: json['name'] as String,
      code: json['code'] as String,
      status: json['status'] as String,
    );
  }
}

/// Academic summary returned for authenticated students on `GET /api/v1/auth/me`.
class StudentProfileSummary {
  const StudentProfileSummary({
    required this.admissionNumber,
    required this.studentCardCode,
    this.gradeLevel,
  });

  final String admissionNumber;
  final String studentCardCode;
  final int? gradeLevel;

  factory StudentProfileSummary.fromJson(Map<String, dynamic> json) {
    return StudentProfileSummary(
      admissionNumber: json['admission_number'] as String,
      studentCardCode: json['student_card_code'] as String,
      gradeLevel: json['grade_level'] as int?,
    );
  }
}

/// Session response payload returned by `/login` and `/refresh` for mobile clients.
class TokenSessionResponse {
  const TokenSessionResponse({
    required this.accessToken,
    required this.expiresIn,
    this.refreshToken,
    required this.user,
    this.school,
  });

  final String accessToken;
  final int expiresIn;
  final String? refreshToken;
  final AuthUser user;
  final AuthSchool? school;

  factory TokenSessionResponse.fromJson(Map<String, dynamic> json) {
    final schoolJson = json['school'] as Map<String, dynamic>?;
    return TokenSessionResponse(
      accessToken: json['access_token'] as String,
      expiresIn: (json['expires_in'] as num).toInt(),
      refreshToken: json['refresh_token'] as String?,
      user: AuthUser.fromJson(json['user'] as Map<String, dynamic>),
      school: schoolJson != null ? AuthSchool.fromJson(schoolJson) : null,
    );
  }
}

/// Authenticated profile payload returned by `GET /api/v1/auth/me`.
class MeResponse {
  const MeResponse({
    required this.user,
    this.school,
    this.studentProfile,
  });

  final AuthUser user;
  final AuthSchool? school;
  final StudentProfileSummary? studentProfile;

  factory MeResponse.fromJson(Map<String, dynamic> json) {
    final schoolJson = json['school'] as Map<String, dynamic>?;
    final profileJson = json['student_profile'] as Map<String, dynamic>?;
    return MeResponse(
      user: AuthUser.fromJson(json['user'] as Map<String, dynamic>),
      school: schoolJson != null ? AuthSchool.fromJson(schoolJson) : null,
      studentProfile:
          profileJson != null ? StudentProfileSummary.fromJson(profileJson) : null,
    );
  }
}

/// Request payload for Teacher or Parent sign-in.
class StaffOrParentLoginInput {
  const StaffOrParentLoginInput({
    required this.schoolCode,
    required this.role,
    required this.identifierType,
    required this.identifier,
    required this.password,
  });

  final String schoolCode;
  final UserRole role;
  final IdentifierType identifierType;
  final String identifier;
  final String password;

  Map<String, dynamic> toJson() => {
        'school_code': schoolCode.trim().toUpperCase(),
        'role': role.wireValue,
        'identifier_type': identifierType.wireValue,
        'identifier': identifier.trim(),
        'password': password,
      };
}

/// Request payload for Student sign-in via school code and admission number.
class StudentAdmissionLoginInput {
  const StudentAdmissionLoginInput({
    required this.schoolCode,
    required this.admissionNumber,
    required this.password,
  });

  final String schoolCode;
  final String admissionNumber;
  final String password;

  Map<String, dynamic> toJson() => {
        'school_code': schoolCode.trim().toUpperCase(),
        'admission_number': admissionNumber.trim(),
        'password': password,
      };
}

/// Request payload for Student sign-in via globally unique student card code.
class StudentCardLoginInput {
  const StudentCardLoginInput({
    required this.studentCardCode,
    required this.password,
  });

  final String studentCardCode;
  final String password;

  Map<String, dynamic> toJson() => {
        'student_card_code': studentCardCode.trim().toUpperCase(),
        'password': password,
      };
}

/// Payload for redeeming an emailed staff, parent, or student onboarding invite.
class AcceptInviteInput {
  const AcceptInviteInput({
    required this.token,
    this.fullName,
    required this.newPassword,
  });

  final String token;
  final String? fullName;
  final String newPassword;

  Map<String, dynamic> toJson() {
    final trimmedName = fullName?.trim();
    return {
      'token': token.trim(),
      if (trimmedName != null && trimmedName.isNotEmpty) 'full_name': trimmedName,
      'new_password': newPassword,
    };
  }
}

/// Response returned after accepting an invite.
class AcceptInviteResult {
  const AcceptInviteResult({
    required this.accepted,
    required this.userId,
    required this.schoolId,
    required this.role,
    required this.activated,
  });

  final bool accepted;
  final String userId;
  final String schoolId;
  final UserRole role;
  final bool activated;

  factory AcceptInviteResult.fromJson(Map<String, dynamic> json) {
    return AcceptInviteResult(
      accepted: json['accepted'] as bool,
      userId: json['user_id'] as String,
      schoolId: json['school_id'] as String,
      role: UserRole.fromWire(json['role'] as String?),
      activated: json['activated'] as bool,
    );
  }
}

/// Payload for activating a student account with school code, admission number, and 8-char code.
class StudentActivateByAdmissionInput {
  const StudentActivateByAdmissionInput({
    required this.schoolCode,
    required this.admissionNumber,
    required this.activationCode,
    required this.newPassword,
  });

  final String schoolCode;
  final String admissionNumber;
  final String activationCode;
  final String newPassword;

  Map<String, dynamic> toJson() => {
        'school_code': schoolCode.trim().toUpperCase(),
        'admission_number': admissionNumber.trim(),
        'activation_code': activationCode.trim().toUpperCase(),
        'new_password': newPassword,
      };
}

/// Payload for activating a student account with card code and 8-char activation code.
class StudentActivateByCardInput {
  const StudentActivateByCardInput({
    required this.studentCardCode,
    required this.activationCode,
    required this.newPassword,
  });

  final String studentCardCode;
  final String activationCode;
  final String newPassword;

  Map<String, dynamic> toJson() => {
        'student_card_code': studentCardCode.trim().toUpperCase(),
        'activation_code': activationCode.trim().toUpperCase(),
        'new_password': newPassword,
      };
}

/// Confirmation returned when student activation passes code and consent checks.
class ActivateStudentResult {
  const ActivateStudentResult({
    required this.activated,
    required this.studentId,
    required this.schoolId,
    required this.schoolCode,
    required this.admissionNumber,
    required this.studentCardCode,
  });

  final bool activated;
  final String studentId;
  final String schoolId;
  final String schoolCode;
  final String admissionNumber;
  final String studentCardCode;

  factory ActivateStudentResult.fromJson(Map<String, dynamic> json) {
    return ActivateStudentResult(
      activated: json['activated'] as bool,
      studentId: json['student_id'] as String,
      schoolId: json['school_id'] as String,
      schoolCode: json['school_code'] as String,
      admissionNumber: json['admission_number'] as String,
      studentCardCode: json['student_card_code'] as String,
    );
  }
}

/// Payload for requesting an email password reset link.
class ForgotPasswordInput {
  const ForgotPasswordInput({
    required this.schoolCode,
    required this.role,
    required this.email,
  });

  final String schoolCode;
  final UserRole role;
  final String email;

  Map<String, dynamic> toJson() => {
        'school_code': schoolCode.trim().toUpperCase(),
        'role': role.wireValue,
        'email': email.trim().toLowerCase(),
      };
}

/// Payload for redeeming a self-service 30-minute reset token.
class ResetPasswordInput {
  const ResetPasswordInput({
    required this.token,
    required this.newPassword,
  });

  final String token;
  final String newPassword;

  Map<String, dynamic> toJson() => {
        'token': token.trim(),
        'new_password': newPassword,
      };
}

/// Payload for redeeming an 8-char parent/admin assisted reset code by admission number.
class RedeemResetByAdmissionInput {
  const RedeemResetByAdmissionInput({
    required this.schoolCode,
    required this.admissionNumber,
    required this.resetCode,
    required this.newPassword,
  });

  final String schoolCode;
  final String admissionNumber;
  final String resetCode;
  final String newPassword;

  Map<String, dynamic> toJson() => {
        'school_code': schoolCode.trim().toUpperCase(),
        'admission_number': admissionNumber.trim(),
        'reset_code': resetCode.trim().toUpperCase(),
        'new_password': newPassword,
      };
}

/// Payload for redeeming an 8-char assisted reset code by student card code.
class RedeemResetByCardInput {
  const RedeemResetByCardInput({
    required this.studentCardCode,
    required this.resetCode,
    required this.newPassword,
  });

  final String studentCardCode;
  final String resetCode;
  final String newPassword;

  Map<String, dynamic> toJson() => {
        'student_card_code': studentCardCode.trim().toUpperCase(),
        'reset_code': resetCode.trim().toUpperCase(),
        'new_password': newPassword,
      };
}
