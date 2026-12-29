// Self-service password reset request screen with uniform non-enumerating feedback.

import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../core/network/api_error.dart';
import '../../../core/theme/vidya_tokens.dart';
import '../../../l10n/app_localizations.dart';
import '../../../shared/widgets/vidya_components.dart';
import '../application/auth_controller.dart';
import '../domain/auth_models.dart';
import 'auth_validators.dart';

/// Requests a 30-minute reset email for Teacher, Parent, or email-enabled Student accounts.
class ForgotPasswordScreen extends ConsumerStatefulWidget {
  const ForgotPasswordScreen({super.key});

  @override
  ConsumerState<ForgotPasswordScreen> createState() => _ForgotPasswordScreenState();
}

class _ForgotPasswordScreenState extends ConsumerState<ForgotPasswordScreen> {
  final _formKey = GlobalKey<FormState>();
  final _schoolCodeCtrl = TextEditingController();
  final _emailCtrl = TextEditingController();

  UserRole _selectedRole = UserRole.teacher;
  bool _submitting = false;
  String? _successMessage;
  String? _errorMessage;

  @override
  void dispose() {
    _schoolCodeCtrl.dispose();
    _emailCtrl.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    if (_submitting || !(_formKey.currentState?.validate() ?? false)) {
      return;
    }

    setState(() {
      _submitting = true;
      _errorMessage = null;
      _successMessage = null;
    });

    try {
      final msg = await ref.read(authRepositoryProvider).requestForgotPassword(
            ForgotPasswordInput(
              schoolCode: _schoolCodeCtrl.text,
              role: _selectedRole,
              email: _emailCtrl.text,
            ),
          );
      if (mounted) {
        setState(() {
          _successMessage = msg;
        });
      }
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
      setState(() {
        _errorMessage = 'Could not reach the server. Check your connection and try again.';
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
    final theme = Theme.of(context);

    return Scaffold(
      appBar: AppBar(title: Text(l10n.forgotPasswordTitle)),
      body: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(VidyaSpacing.lg),
          child: Center(
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 440),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  VidyaCard(
                    child: Form(
                      key: _formKey,
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.stretch,
                        children: [
                          Text(
                            l10n.forgotPasswordSubtitle,
                            style: theme.textTheme.bodyMedium?.copyWith(
                              color: VidyaColors.textSecondary,
                            ),
                          ),
                          const SizedBox(height: VidyaSpacing.md),
                          if (_successMessage != null) ...[
                            VidyaAlertBanner(
                              variant: VidyaAlertVariant.success,
                              title: 'Check your email',
                              message: _successMessage!,
                            ),
                            const SizedBox(height: VidyaSpacing.md),
                          ],
                          if (_errorMessage != null) ...[
                            VidyaAlertBanner(
                              variant: VidyaAlertVariant.error,
                              title: 'Request failed',
                              message: _errorMessage!,
                            ),
                            const SizedBox(height: VidyaSpacing.md),
                          ],
                          VidyaSegmentedSelector<UserRole>(
                            selected: _selectedRole,
                            onChanged: (role) => setState(() => _selectedRole = role),
                            options: [
                              VidyaSegmentOption(
                                value: UserRole.teacher,
                                label: l10n.roleTeacher,
                              ),
                              VidyaSegmentOption(
                                value: UserRole.parent,
                                label: l10n.roleParent,
                              ),
                              VidyaSegmentOption(
                                value: UserRole.student,
                                label: l10n.roleStudent,
                              ),
                            ],
                          ),
                          const SizedBox(height: VidyaSpacing.md),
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
                          TextFormField(
                            controller: _emailCtrl,
                            keyboardType: TextInputType.emailAddress,
                            autocorrect: false,
                            enableSuggestions: false,
                            validator: validateEmailAddress,
                            onFieldSubmitted: (_) => _submit(),
                            decoration: InputDecoration(
                              labelText: l10n.emailAddressLabel,
                            ),
                          ),
                          const SizedBox(height: VidyaSpacing.lg),
                          FilledButton(
                            onPressed: _submitting ? null : _submit,
                            child: Text(
                              _submitting ? 'Sending...' : l10n.sendResetLinkButton,
                            ),
                          ),
                        ],
                      ),
                    ),
                  ),
                  const SizedBox(height: VidyaSpacing.md),
                  VidyaCard(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.stretch,
                      children: [
                        Text(l10n.studentNoEmailResetHint, style: theme.textTheme.bodySmall),
                        const SizedBox(height: VidyaSpacing.sm),
                        OutlinedButton(
                          onPressed: () => context.push('/reset-password'),
                          child: Text(l10n.alreadyHaveResetTokenLink),
                        ),
                        const SizedBox(height: VidyaSpacing.sm),
                        TextButton(
                          onPressed: () => context.push('/redeem-assisted-reset'),
                          child: Text(l10n.redeemAssistedResetLink),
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
