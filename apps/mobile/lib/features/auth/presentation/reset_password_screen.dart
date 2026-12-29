// Email password-reset token redemption screen protected with FLAG_SECURE.

import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../core/network/api_error.dart';
import '../../../core/security/screen_security.dart';
import '../../../core/theme/vidya_tokens.dart';
import '../../../l10n/app_localizations.dart';
import '../../../shared/widgets/vidya_components.dart';
import '../application/auth_controller.dart';
import '../domain/auth_models.dart';
import 'auth_validators.dart';

/// Sets a new password using a single-use 30-minute emailed reset token.
class ResetPasswordScreen extends ConsumerStatefulWidget {
  const ResetPasswordScreen({super.key, this.initialToken});

  final String? initialToken;

  @override
  ConsumerState<ResetPasswordScreen> createState() => _ResetPasswordScreenState();
}

class _ResetPasswordScreenState extends ConsumerState<ResetPasswordScreen> {
  final _formKey = GlobalKey<FormState>();
  late final TextEditingController _tokenCtrl;
  final _passwordCtrl = TextEditingController();
  final _confirmCtrl = TextEditingController();

  bool _submitting = false;
  bool _completed = false;
  String? _errorMessage;

  @override
  void initState() {
    super.initState();
    _tokenCtrl = TextEditingController(text: (widget.initialToken ?? '').trim());
  }

  @override
  void dispose() {
    _tokenCtrl.dispose();
    _passwordCtrl.dispose();
    _confirmCtrl.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    if (_submitting || !(_formKey.currentState?.validate() ?? false)) {
      return;
    }

    setState(() {
      _submitting = true;
      _errorMessage = null;
    });

    try {
      await ref.read(authRepositoryProvider).resetPassword(
            ResetPasswordInput(
              token: _tokenCtrl.text,
              newPassword: _passwordCtrl.text,
            ),
          );
      _tokenCtrl.clear();
      _passwordCtrl.clear();
      _confirmCtrl.clear();
      if (mounted) {
        setState(() {
          _completed = true;
        });
      }
    } on ApiError catch (err) {
      if (!mounted) {
        return;
      }
      final fields = extractFieldErrors(err);
      setState(() {
        _errorMessage = fields['new_password'] ?? formatFriendlyApiError(err);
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

    return SensitiveScreenGuard(
      child: Scaffold(
        appBar: AppBar(title: Text(l10n.resetPasswordTitle)),
        body: SafeArea(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(VidyaSpacing.lg),
            child: Center(
              child: ConstrainedBox(
                constraints: const BoxConstraints(maxWidth: 440),
                child: VidyaCard(
                  child: _completed
                      ? Column(
                          crossAxisAlignment: CrossAxisAlignment.stretch,
                          children: [
                            const VidyaAlertBanner(
                              variant: VidyaAlertVariant.success,
                              title: 'Password updated',
                              message:
                                  'Your new password is saved and all earlier sessions were signed out.',
                            ),
                            const SizedBox(height: VidyaSpacing.lg),
                            FilledButton(
                              onPressed: () => context.go('/login'),
                              child: Text(l10n.backToSignIn),
                            ),
                          ],
                        )
                      : Form(
                          key: _formKey,
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.stretch,
                            children: [
                              Text(
                                l10n.resetPasswordSubtitle,
                                style: theme.textTheme.bodyMedium?.copyWith(
                                  color: VidyaColors.textSecondary,
                                ),
                              ),
                              const SizedBox(height: VidyaSpacing.md),
                              if (_errorMessage != null) ...[
                                VidyaAlertBanner(
                                  variant: VidyaAlertVariant.error,
                                  title: 'Reset failed',
                                  message: _errorMessage!,
                                ),
                                const SizedBox(height: VidyaSpacing.md),
                              ],
                              TextFormField(
                                controller: _tokenCtrl,
                                autocorrect: false,
                                enableSuggestions: false,
                                textInputAction: TextInputAction.next,
                                validator: (val) =>
                                    validateOpaqueToken(val, fieldLabel: 'reset token'),
                                decoration: InputDecoration(
                                  labelText: l10n.resetTokenLabel,
                                ),
                              ),
                              const SizedBox(height: VidyaSpacing.md),
                              VidyaPasswordField(
                                controller: _passwordCtrl,
                                label: 'New password',
                                helperText:
                                    'Teachers & Parents need at least 12 characters; Students need at least 8.',
                                textInputAction: TextInputAction.next,
                                validator: (val) => validateNewPassword(val, minLength: 8),
                              ),
                              const SizedBox(height: VidyaSpacing.md),
                              VidyaPasswordField(
                                controller: _confirmCtrl,
                                label: l10n.confirmPasswordLabel,
                                validator: (val) =>
                                    validateConfirmPassword(val, _passwordCtrl.text),
                                onFieldSubmitted: (_) => _submit(),
                              ),
                              const SizedBox(height: VidyaSpacing.lg),
                              FilledButton(
                                onPressed: _submitting ? null : _submit,
                                child: Text(
                                  _submitting ? 'Updating...' : l10n.updatePasswordButton,
                                ),
                              ),
                            ],
                          ),
                        ),
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}
