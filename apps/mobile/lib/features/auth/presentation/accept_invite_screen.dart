// Emailed invitation redemption screen scoped with FLAG_SECURE against token capture.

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

/// Redeems emailed Teacher, Parent, or Student onboarding invitations.
class AcceptInviteScreen extends ConsumerStatefulWidget {
  const AcceptInviteScreen({super.key, this.initialToken});

  final String? initialToken;

  @override
  ConsumerState<AcceptInviteScreen> createState() => _AcceptInviteScreenState();
}

class _AcceptInviteScreenState extends ConsumerState<AcceptInviteScreen> {
  final _formKey = GlobalKey<FormState>();
  late final TextEditingController _tokenCtrl;
  final _fullNameCtrl = TextEditingController();
  final _passwordCtrl = TextEditingController();
  final _confirmCtrl = TextEditingController();

  bool _submitting = false;
  bool _accepted = false;
  String? _errorMessage;

  @override
  void initState() {
    super.initState();
    _tokenCtrl = TextEditingController(text: (widget.initialToken ?? '').trim());
  }

  @override
  void dispose() {
    _tokenCtrl.dispose();
    _fullNameCtrl.dispose();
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
      await ref.read(authRepositoryProvider).acceptInvite(
            AcceptInviteInput(
              token: _tokenCtrl.text,
              fullName: _fullNameCtrl.text.trim().isEmpty ? null : _fullNameCtrl.text,
              newPassword: _passwordCtrl.text,
            ),
          );
      _tokenCtrl.clear();
      _passwordCtrl.clear();
      _confirmCtrl.clear();
      if (mounted) {
        setState(() {
          _accepted = true;
        });
      }
    } on ApiError catch (err) {
      if (!mounted) {
        return;
      }
      final fields = extractFieldErrors(err);
      setState(() {
        _errorMessage = fields['new_password'] ?? fields['full_name'] ?? formatFriendlyApiError(err);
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
        appBar: AppBar(title: Text(l10n.acceptInviteTitle)),
        body: SafeArea(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(VidyaSpacing.lg),
            child: Center(
              child: ConstrainedBox(
                constraints: const BoxConstraints(maxWidth: 440),
                child: VidyaCard(
                  child: _accepted
                      ? Column(
                          crossAxisAlignment: CrossAxisAlignment.stretch,
                          children: [
                            VidyaAlertBanner(
                              variant: VidyaAlertVariant.success,
                              title: l10n.inviteSuccessTitle,
                              message: l10n.inviteSuccessBody,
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
                                l10n.acceptInviteSubtitle,
                                style: theme.textTheme.bodyMedium?.copyWith(
                                  color: VidyaColors.textSecondary,
                                ),
                              ),
                              const SizedBox(height: VidyaSpacing.md),
                              if (_errorMessage != null) ...[
                                VidyaAlertBanner(
                                  variant: VidyaAlertVariant.error,
                                  title: 'Invitation could not be completed',
                                  message: _errorMessage!,
                                ),
                                const SizedBox(height: VidyaSpacing.md),
                              ],
                              TextFormField(
                                controller: _tokenCtrl,
                                autocorrect: false,
                                enableSuggestions: false,
                                textInputAction: TextInputAction.next,
                                validator: (val) => validateOpaqueToken(
                                  val,
                                  fieldLabel: 'invitation token',
                                ),
                                decoration: InputDecoration(
                                  labelText: l10n.inviteTokenLabel,
                                ),
                              ),
                              const SizedBox(height: VidyaSpacing.md),
                              TextFormField(
                                controller: _fullNameCtrl,
                                autocorrect: false,
                                enableSuggestions: false,
                                textInputAction: TextInputAction.next,
                                validator: (val) {
                                  final trimmed = (val ?? '').trim();
                                  if (trimmed.isNotEmpty && trimmed.length < 2) {
                                    return 'Enter at least 2 characters for your full name.';
                                  }
                                  return null;
                                },
                                decoration: InputDecoration(
                                  labelText: l10n.fullNameLabel,
                                  helperText: l10n.fullNameTeacherParentHelper,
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
                                  _submitting ? 'Submitting...' : l10n.acceptInviteButton,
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
