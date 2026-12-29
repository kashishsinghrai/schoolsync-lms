// Reusable form field validators and input normalizers matching server auth constraints.

final RegExp _schoolCodePattern = RegExp(r'^[A-Z0-9_-]{2,32}$');
final RegExp _emailPattern = RegExp(r'^[^@\s]+@[^@\s]+\.[^@\s]+$');
final RegExp _e164PhonePattern = RegExp(r'^\+[1-9]\d{7,14}$');

/// Validates school code syntax after uppercasing and trimming surrounding spaces.
String? validateSchoolCode(String? raw) {
  final normalized = (raw ?? '').trim().toUpperCase();
  if (normalized.isEmpty) {
    return 'School code is required.';
  }
  if (!_schoolCodePattern.hasMatch(normalized)) {
    return 'Enter 2-32 letters, numbers, underscores, or hyphens.';
  }
  return null;
}

/// Validates email format for Teacher/Parent/Student auth forms.
String? validateEmailAddress(String? raw) {
  final normalized = (raw ?? '').trim().toLowerCase();
  if (normalized.isEmpty) {
    return 'Email address is required.';
  }
  if (normalized.length > 255 || !_emailPattern.hasMatch(normalized)) {
    return 'Enter a valid email address.';
  }
  return null;
}

/// Validates strict E.164 phone format (e.g. `+919876543210`).
String? validateE164Phone(String? raw) {
  final normalized = (raw ?? '').trim();
  if (normalized.isEmpty) {
    return 'Phone number is required.';
  }
  if (!_e164PhonePattern.hasMatch(normalized)) {
    return 'Enter phone number with country code (e.g. +919876543210).';
  }
  return null;
}

/// Validates non-empty required login password without imposing create-time length on login.
String? validateRequiredLoginPassword(String? raw) {
  if (raw == null || raw.isEmpty || raw.trim().isEmpty) {
    return 'Password is required.';
  }
  return null;
}

/// Validates new password creation rules (`minLength`: 8 for students, 12 for staff/parents).
String? validateNewPassword(String? raw, {required int minLength}) {
  if (raw == null || raw.trim().isEmpty) {
    return 'New password cannot be empty or spaces only.';
  }
  if (raw.length < minLength) {
    return 'Password must be at least $minLength characters.';
  }
  if (raw.length > 128) {
    return 'Password must not exceed 128 characters.';
  }
  return null;
}

/// Validates confirmation field matches [password].
String? validateConfirmPassword(String? raw, String password) {
  if (raw == null || raw.isEmpty) {
    return 'Please confirm your new password.';
  }
  if (raw != password) {
    return 'Passwords do not match.';
  }
  return null;
}

/// Validates short 8-char school activation/reset codes (server allows 6-32 chars trimmed).
String? validateShortCode(String? raw, {String fieldLabel = 'Code'}) {
  final normalized = (raw ?? '').trim();
  if (normalized.length < 6 || normalized.length > 32) {
    return 'Enter the 8-character $fieldLabel.';
  }
  return null;
}

/// Validates opaque emailed invite or password-reset token strings.
String? validateOpaqueToken(String? raw, {String fieldLabel = 'token'}) {
  final normalized = (raw ?? '').trim();
  if (normalized.length < 16 || normalized.length > 256) {
    return 'Enter the complete $fieldLabel from your email.';
  }
  return null;
}
