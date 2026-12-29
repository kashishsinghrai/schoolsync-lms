// Assisted student password-reset code redemption screen protected with FLAG_SECURE.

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

enum _AssistedLookupMode { admissionNumber, cardCode }

/// Redeems a 2-hour 8-character reset code issued by an active parent or school admin.
class RedeemAssistedResetScreen extends ConsumerStatefulWidget {
  const RedeemAssistedResetScreen({super.key});

  @override
  ConsumerState<RedeemAssistedResetScreen> createState() => _RedeemAssistedResetScreenState();
}

class _RedeemAssistedResetScreenState extends ConsumerState<RedeemAssistedResetScreen> {
  final _formKey = GlobalKey<FormState>();
  final _schoolCodeCtrl = TextEditingController();
  final _admissionCtrl = TextEditingController();
  final _cardCodeCtrl = TextEditingController();
  final _resetCodeCtrl = TextEditingController();
  final _passwordCtrl = TextEditingController();
  final _confirmCtrl = TextEditingController();

  _AssistedLookupMode _mode = _AssistedLookupMode.admissionNumber;
  bool _submitting = false;
  bool _completed = false;
  String? _errorMessage;

  @override
  void dispose() {
    _schoolCodeCtrl.dispose();
    _admissionCtrl.dispose();
    _cardCodeCtrl.dispose();
    _resetCodeCtrl.dispose();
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

    final repo = ref.read(authRepositoryProvider);

    try {
      if (_mode == _AssistedLookupMode.admissionNumber) {
        await repo.redeemAssistedResetByAdmission(
          RedeemResetByAdmissionInput(
            schoolCode: _schoolCodeCtrl.text,
            admissionNumber: _admissionCtrl.text,
            resetCode: _resetCodeCtrl.text,
            newPassword: _passwordCtrl.text,
          ),
        );
      } else {
        await repo.redeemAssistedResetByCard(
          RedeemResetByCardInput(
            studentCardCode: _cardCodeCtrl.text,
            resetCode: _resetCodeCtrl.text,
            newPassword: _passwordCtrl.text,
          ),
        );
      }
      _resetCodeCtrl.clear();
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

    return SensitiveScreenGuard(
      child: Scaffold(
        appBar: AppBar(title: Text(l10n.redeemResetTitle)),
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
                                  'Your student password has been changed and earlier sessions were signed out.',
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
                                l10n.redeemResetSubtitle,
                                style: theme.textTheme.bodyMedium?.copyWith(
                                  color: VidyaColors.textSecondary,
                                ),
                              ),
                              const SizedBox(height: VidyaSpacing.md),
                              if (_errorMessage != null) ...[
                                VidyaAlertBanner(
                                  variant: VidyaAlertVariant.error,
                                  title: 'Reset could not be completed',
                                  message: _errorMessage!,
                                ),
                                const SizedBox(height: VidyaSpacing.md),
                              ],
                              VidyaSegmentedSelector<_AssistedLookupMode>(
                                selected: _mode,
                                onChanged: (mode) => setState(() {
                                  _mode = mode;
                                  _errorMessage = null;
                                }),
                                options: const [
                                  VidyaSegmentOption(
                                    value: _AssistedLookupMode.admissionNumber,
                                    label: 'Admission No.',
                                  ),
                                  VidyaSegmentOption(
                                    value: _AssistedLookupMode.cardCode,
                                    label: 'Card Code',
                                  ),
                                ],
                              ),
                              const SizedBox(height: VidyaSpacing.md),
                              if (_mode == _AssistedLookupMode.admissionNumber) ...[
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
                                  ),
                                ),
                              ],
                              const SizedBox(height: VidyaSpacing.md),
                              TextFormField(
                                controller: _resetCodeCtrl,
                                textCapitalization: TextCapitalization.characters,
                                autocorrect: false,
                                enableSuggestions: false,
                                textInputAction: TextInputAction.next,
                                validator: (val) =>
                                    validateShortCode(val, fieldLabel: 'reset code'),
                                decoration: InputDecoration(
                                  labelText: l10n.resetCodeLabel,
                                ),
                              ),
                              const SizedBox(height: VidyaSpacing.md),
                              VidyaPasswordField(
                                controller: _passwordCtrl,
                                label: 'New password',
                                helperText: 'Minimum 8 characters.',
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
