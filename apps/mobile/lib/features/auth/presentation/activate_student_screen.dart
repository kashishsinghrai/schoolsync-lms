// Contact-less student activation screen supporting admission number or card code with FLAG_SECURE.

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

enum _ActivationLookupMode { admissionNumber, cardCode }

/// Activates a provisioned student account using an 8-character single-use school slip code.
class ActivateStudentScreen extends ConsumerStatefulWidget {
  const ActivateStudentScreen({super.key});

  @override
  ConsumerState<ActivateStudentScreen> createState() => _ActivateStudentScreenState();
}

class _ActivateStudentScreenState extends ConsumerState<ActivateStudentScreen> {
  final _formKey = GlobalKey<FormState>();
  final _schoolCodeCtrl = TextEditingController();
  final _admissionCtrl = TextEditingController();
  final _cardCodeCtrl = TextEditingController();
  final _activationCodeCtrl = TextEditingController();
  final _passwordCtrl = TextEditingController();
  final _confirmCtrl = TextEditingController();

  _ActivationLookupMode _lookupMode = _ActivationLookupMode.admissionNumber;
  bool _submitting = false;
  bool _consentWaitNotice = false;
  String? _errorMessage;
  ActivateStudentResult? _result;

  @override
  void dispose() {
    _schoolCodeCtrl.dispose();
    _admissionCtrl.dispose();
    _cardCodeCtrl.dispose();
    _activationCodeCtrl.dispose();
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
      _consentWaitNotice = false;
    });

    final repo = ref.read(authRepositoryProvider);

    try {
      final ActivateStudentResult res;
      if (_lookupMode == _ActivationLookupMode.admissionNumber) {
        res = await repo.activateStudentByAdmission(
          StudentActivateByAdmissionInput(
            schoolCode: _schoolCodeCtrl.text,
            admissionNumber: _admissionCtrl.text,
            activationCode: _activationCodeCtrl.text,
            newPassword: _passwordCtrl.text,
          ),
        );
      } else {
        res = await repo.activateStudentByCard(
          StudentActivateByCardInput(
            studentCardCode: _cardCodeCtrl.text,
            activationCode: _activationCodeCtrl.text,
            newPassword: _passwordCtrl.text,
          ),
        );
      }
      _activationCodeCtrl.clear();
      _passwordCtrl.clear();
      _confirmCtrl.clear();
      if (mounted) {
        setState(() {
          _result = res;
        });
      }
    } on ApiError catch (err) {
      if (!mounted) {
        return;
      }
      if (err.code == 'CONSENT_REQUIRED') {
        // Server verified the activation code before checking parental consent and did not
        // consume the code, so students can retry directly once their parent grants consent.
        setState(() {
          _consentWaitNotice = true;
          _errorMessage =
              'Your activation code was verified, but parental consent for student portal access '
              'is not enabled yet. Ask your parent or school office to enable consent, then try again — '
              'your code has not been used up.';
        });
      } else {
        setState(() {
          _errorMessage = formatFriendlyApiError(err);
        });
      }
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
    final completed = _result;

    return SensitiveScreenGuard(
      child: Scaffold(
        appBar: AppBar(title: Text(l10n.activateStudentTitle)),
        body: SafeArea(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(VidyaSpacing.lg),
            child: Center(
              child: ConstrainedBox(
                constraints: const BoxConstraints(maxWidth: 440),
                child: VidyaCard(
                  child: completed != null
                      ? Column(
                          crossAxisAlignment: CrossAxisAlignment.stretch,
                          children: [
                            VidyaAlertBanner(
                              variant: VidyaAlertVariant.success,
                              title: l10n.activationSuccessTitle,
                              message: l10n.activationSuccessBody,
                            ),
                            const SizedBox(height: VidyaSpacing.md),
                            Text(
                              'Admission number: ${completed.admissionNumber}',
                              style: theme.textTheme.bodyMedium,
                            ),
                            const SizedBox(height: VidyaSpacing.xs),
                            Text(
                              'Card code: ${completed.studentCardCode}',
                              style: VidyaTypography.tabular(theme.textTheme.bodyMedium!),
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
                                l10n.activateStudentSubtitle,
                                style: theme.textTheme.bodyMedium?.copyWith(
                                  color: VidyaColors.textSecondary,
                                ),
                              ),
                              const SizedBox(height: VidyaSpacing.md),
                              if (_errorMessage != null) ...[
                                VidyaAlertBanner(
                                  variant: _consentWaitNotice
                                      ? VidyaAlertVariant.warning
                                      : VidyaAlertVariant.error,
                                  title: _consentWaitNotice
                                      ? 'Waiting for parent consent'
                                      : 'Activation could not be completed',
                                  message: _errorMessage!,
                                ),
                                const SizedBox(height: VidyaSpacing.md),
                              ],
                              VidyaSegmentedSelector<_ActivationLookupMode>(
                                selected: _lookupMode,
                                onChanged: (mode) => setState(() {
                                  _lookupMode = mode;
                                  _errorMessage = null;
                                  _consentWaitNotice = false;
                                }),
                                options: const [
                                  VidyaSegmentOption(
                                    value: _ActivationLookupMode.admissionNumber,
                                    label: 'Admission No.',
                                  ),
                                  VidyaSegmentOption(
                                    value: _ActivationLookupMode.cardCode,
                                    label: 'Card Code',
                                  ),
                                ],
                              ),
                              const SizedBox(height: VidyaSpacing.md),
                              if (_lookupMode == _ActivationLookupMode.admissionNumber) ...[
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
                                controller: _activationCodeCtrl,
                                textCapitalization: TextCapitalization.characters,
                                autocorrect: false,
                                enableSuggestions: false,
                                textInputAction: TextInputAction.next,
                                validator: (val) => validateShortCode(
                                  val,
                                  fieldLabel: 'activation code',
                                ),
                                decoration: InputDecoration(
                                  labelText: l10n.activationCodeLabel,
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
                                  _submitting ? 'Activating...' : l10n.activateStudentButton,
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
