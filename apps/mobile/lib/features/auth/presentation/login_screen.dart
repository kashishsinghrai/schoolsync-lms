// Role-aware VidyaSetu mobile sign-in screen for Teacher, Parent, and Student accounts.

import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../core/network/api_error.dart';
import '../../../core/theme/vidya_tokens.dart';
import '../../../l10n/app_localizations.dart';
import '../../../shared/widgets/language_selector.dart';
import '../../../shared/widgets/vidya_components.dart';
import '../application/auth_controller.dart';
import '../domain/auth_models.dart';
import 'auth_validators.dart';

enum _StudentSignInMode { admissionNumber, cardCode }

/// Sign-in page restricting role selection strictly to Teacher, Parent, and Student.
class LoginScreen extends ConsumerStatefulWidget {
  const LoginScreen({super.key});

  @override
  ConsumerState<LoginScreen> createState() => _LoginScreenState();
}

class _LoginScreenState extends ConsumerState<LoginScreen> {
  final _formKey = GlobalKey<FormState>();
  final _schoolCodeCtrl = TextEditingController();
  final _staffIdentifierCtrl = TextEditingController();
  final _admissionCtrl = TextEditingController();
  final _cardCodeCtrl = TextEditingController();
  final _passwordCtrl = TextEditingController();

  UserRole _selectedRole = UserRole.teacher;
  IdentifierType _identifierType = IdentifierType.email;
  _StudentSignInMode _studentMode = _StudentSignInMode.admissionNumber;
  bool _submitting = false;
  String? _errorMessage;

  @override
  void dispose() {
    _schoolCodeCtrl.dispose();
    _staffIdentifierCtrl.dispose();
    _admissionCtrl.dispose();
    _cardCodeCtrl.dispose();
    _passwordCtrl.dispose();
    super.dispose();
  }

  void _switchRole(UserRole role) {
    if (_selectedRole == role) {
      return;
    }
    setState(() {
      _selectedRole = role;
      _errorMessage = null;
    });
    _formKey.currentState?.reset();
  }

  Future<void> _submit() async {
    if (_submitting) {
      return;
    }
    if (!(_formKey.currentState?.validate() ?? false)) {
      return;
    }

    setState(() {
      _submitting = true;
      _errorMessage = null;
    });

    final repo = ref.read(authRepositoryProvider);
    final controller = ref.read(authControllerProvider.notifier);

    try {
      final TokenSessionResponse session;
      if (_selectedRole == UserRole.student) {
        if (_studentMode == _StudentSignInMode.admissionNumber) {
          session = await repo.loginStudentByAdmission(
            StudentAdmissionLoginInput(
              schoolCode: _schoolCodeCtrl.text.trim().toUpperCase(),
              admissionNumber: _admissionCtrl.text.trim(),
              password: _passwordCtrl.text,
            ),
          );
        } else {
          session = await repo.loginStudentByCard(
            StudentCardLoginInput(
              studentCardCode: _cardCodeCtrl.text.trim().toUpperCase(),
              password: _passwordCtrl.text,
            ),
          );
        }
      } else {
        session = await repo.loginStaffOrParent(
          StaffOrParentLoginInput(
            schoolCode: _schoolCodeCtrl.text.trim().toUpperCase(),
            role: _selectedRole,
            identifierType: _identifierType,
            identifier: _staffIdentifierCtrl.text.trim(),
            password: _passwordCtrl.text,
          ),
        );
      }

      // Clear sensitive password field immediately after authentication handshake.
      _passwordCtrl.clear();
      await controller.completeLogin(session);
    } on ApiError catch (err) {
      if (!mounted) {
        return;
      }
      setState(() {
        _errorMessage = formatFriendlyApiError(err);
      });
    } catch (_) {
      if (!mounted) {
        return;
      }
      final fallbackMsg = AppLocalizations.of(context).signInConnectionError;
      setState(() {
        _errorMessage = fallbackMsg;
      });
    } finally {
      if (mounted) {
        setState(() {
          _submitting = false;
        });
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final authState = ref.watch(authControllerProvider);
    final theme = Theme.of(context);

    return Scaffold(
      body: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(VidyaSpacing.lg),
          child: Center(
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 440),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Row(
                    children: [
                      Container(
                        width: 44,
                        height: 44,
                        decoration: BoxDecoration(
                          color: VidyaColors.primarySoft,
                          borderRadius: BorderRadius.circular(VidyaRadii.md),
                        ),
                        child: const Icon(
                          Icons.verified_user_outlined,
                          color: VidyaColors.primary,
                          size: 24,
                        ),
                      ),
                      const SizedBox(width: VidyaSpacing.sm),
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(l10n.appTitle, style: theme.textTheme.titleLarge),
                            Text(l10n.brandTagline, style: theme.textTheme.bodySmall),
                          ],
                        ),
                      ),
                      const SizedBox(width: VidyaSpacing.xs),
                      const LanguageSelector(compact: true),
                    ],
                  ),
                  const SizedBox(height: VidyaSpacing.lg),
                  Text(l10n.loginTitle, style: theme.textTheme.headlineMedium),
                  const SizedBox(height: VidyaSpacing.xs),
                  Text(
                    l10n.loginSubtitle,
                    style: theme.textTheme.bodyMedium?.copyWith(
                      color: VidyaColors.textSecondary,
                    ),
                  ),
                  const SizedBox(height: VidyaSpacing.md),
                  if (authState.noticeMessage != null && _errorMessage == null) ...[
                    VidyaAlertBanner(
                      variant: VidyaAlertVariant.info,
                      title: l10n.sessionNoticeTitle,
                      message: authState.noticeMessage!,
                    ),
                    const SizedBox(height: VidyaSpacing.md),
                  ],
                  if (_errorMessage != null) ...[
                    VidyaAlertBanner(
                      variant: VidyaAlertVariant.error,
                      title: l10n.signInFailedTitle,
                      message: _errorMessage!,
                    ),
                    const SizedBox(height: VidyaSpacing.md),
                  ],
                  VidyaCard(
                    child: Form(
                      key: _formKey,
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.stretch,
                        children: [
                          Text(l10n.roleLabel, style: theme.textTheme.labelMedium),
                          const SizedBox(height: VidyaSpacing.sm),
                          VidyaSegmentedSelector<UserRole>(
                            selected: _selectedRole,
                            onChanged: _switchRole,
                            options: [
                              VidyaSegmentOption(
                                value: UserRole.teacher,
                                label: l10n.roleTeacher,
                                icon: Icons.school_outlined,
                              ),
                              VidyaSegmentOption(
                                value: UserRole.parent,
                                label: l10n.roleParent,
                                icon: Icons.family_restroom_outlined,
                              ),
                              VidyaSegmentOption(
                                value: UserRole.student,
                                label: l10n.roleStudent,
                                icon: Icons.badge_outlined,
                              ),
                            ],
                          ),
                          const SizedBox(height: VidyaSpacing.md),
                          if (_selectedRole == UserRole.student) ...[
                            VidyaSegmentedSelector<_StudentSignInMode>(
                              selected: _studentMode,
                              onChanged: (mode) => setState(() {
                                _studentMode = mode;
                                _errorMessage = null;
                              }),
                              options: const [
                                VidyaSegmentOption(
                                  value: _StudentSignInMode.admissionNumber,
                                  label: 'Admission No.',
                                ),
                                VidyaSegmentOption(
                                  value: _StudentSignInMode.cardCode,
                                  label: 'Card Code',
                                ),
                              ],
                            ),
                            const SizedBox(height: VidyaSpacing.md),
                          ],
                          if (_selectedRole != UserRole.student ||
                              _studentMode == _StudentSignInMode.admissionNumber) ...[
                            TextFormField(
                              controller: _schoolCodeCtrl,
                              textCapitalization: TextCapitalization.characters,
                              autocorrect: false,
                              enableSuggestions: false,
                              textInputAction: TextInputAction.next,
                              validator: validateSchoolCode,
                              decoration: InputDecoration(
                                labelText: l10n.schoolCodeLabel,
                                hintText: l10n.schoolCodeHint,
                              ),
                            ),
                            const SizedBox(height: VidyaSpacing.md),
                          ],
                          if (_selectedRole != UserRole.student) ...[
                            VidyaSegmentedSelector<IdentifierType>(
                              selected: _identifierType,
                              onChanged: (type) => setState(() {
                                _identifierType = type;
                                _staffIdentifierCtrl.clear();
                                _errorMessage = null;
                              }),
                              options: [
                                VidyaSegmentOption(
                                  value: IdentifierType.email,
                                  label: l10n.identifierTypeEmail,
                                  icon: Icons.mail_outline,
                                ),
                                VidyaSegmentOption(
                                  value: IdentifierType.phone,
                                  label: l10n.identifierTypePhone,
                                  icon: Icons.phone_outlined,
                                ),
                              ],
                            ),
                            const SizedBox(height: VidyaSpacing.md),
                            TextFormField(
                              controller: _staffIdentifierCtrl,
                              keyboardType: _identifierType == IdentifierType.email
                                  ? TextInputType.emailAddress
                                  : TextInputType.phone,
                              autocorrect: false,
                              enableSuggestions: false,
                              textInputAction: TextInputAction.next,
                              validator: _identifierType == IdentifierType.email
                                  ? validateEmailAddress
                                  : validateE164Phone,
                              decoration: InputDecoration(
                                labelText: _identifierType == IdentifierType.email
                                    ? l10n.emailAddressLabel
                                    : l10n.phoneNumberLabel,
                                hintText: _identifierType == IdentifierType.phone
                                    ? l10n.phoneNumberHint
                                    : null,
                              ),
                            ),
                          ] else if (_studentMode == _StudentSignInMode.admissionNumber) ...[
                            TextFormField(
                              controller: _admissionCtrl,
                              autocorrect: false,
                              enableSuggestions: false,
                              textInputAction: TextInputAction.next,
                              validator: (val) => (val == null || val.trim().isEmpty)
                                  ? 'Admission number is required.'
                                  : null,
                              decoration: InputDecoration(
                                labelText: l10n.admissionNumberLabel,
                              ),
                            ),
                          ] else ...[
                            TextFormField(
                              controller: _cardCodeCtrl,
                              textCapitalization: TextCapitalization.characters,
                              autocorrect: false,
                              enableSuggestions: false,
                              textInputAction: TextInputAction.next,
                              validator: (val) => (val == null || val.trim().length < 2)
                                  ? 'Enter your student card code.'
                                  : null,
                              decoration: InputDecoration(
                                labelText: l10n.studentCardCodeLabel,
                                helperText: l10n.studentCardPasswordHint,
                                helperMaxLines: 2,
                              ),
                            ),
                          ],
                          const SizedBox(height: VidyaSpacing.md),
                          VidyaPasswordField(
                            controller: _passwordCtrl,
                            label: l10n.passwordLabel,
                            validator: validateRequiredLoginPassword,
                            onFieldSubmitted: (_) => _submit(),
                          ),
                          const SizedBox(height: VidyaSpacing.lg),
                          FilledButton(
                            onPressed: _submitting ? null : _submit,
                            child: Text(
                              _submitting ? l10n.signingInButton : l10n.signInButton,
                            ),
                          ),
                        ],
                      ),
                    ),
                  ),
                  const SizedBox(height: VidyaSpacing.md),
                  VidyaCard(
                    padding: const EdgeInsets.symmetric(
                      horizontal: VidyaSpacing.md,
                      vertical: VidyaSpacing.sm,
                    ),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.stretch,
                      children: [
                        Wrap(
                          alignment: WrapAlignment.spaceBetween,
                          spacing: VidyaSpacing.sm,
                          children: [
                            TextButton(
                              onPressed: () => context.push('/activate-student'),
                              child: Text(l10n.activateStudentLink),
                            ),
                            TextButton(
                              onPressed: () => context.push('/accept-invite'),
                              child: Text(l10n.acceptInviteLink),
                            ),
                            TextButton(
                              onPressed: () => context.push('/forgot-password'),
                              child: Text(l10n.forgotPasswordLink),
                            ),
                            TextButton(
                              onPressed: () => context.push('/redeem-assisted-reset'),
                              child: Text(l10n.redeemAssistedResetLink),
                            ),
                          ],
                        ),
                        const Divider(),
                        Padding(
                          padding: const EdgeInsets.symmetric(vertical: VidyaSpacing.sm),
                          child: Text(
                            l10n.adminWebRedirectNote,
                            style: theme.textTheme.bodySmall,
                            textAlign: TextAlign.center,
                          ),
                        ),
                      ],
                    ),
                  ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}
