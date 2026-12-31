// Shared VidyaSetu bordered cards, alerts, segmented selectors, and password inputs.

import 'package:material_ui/material_ui.dart';

import '../../core/theme/vidya_tokens.dart';

/// Semantic alert variants always paired with icons and clear text labels (never color-only).
enum VidyaAlertVariant {
  info,
  success,
  warning,
  error,
}

/// Bordered notification banner for form feedback, consent notices, and rate-limit guidance.
class VidyaAlertBanner extends StatelessWidget {
  const VidyaAlertBanner({
    super.key,
    required this.variant,
    required this.title,
    required this.message,
  });

  final VidyaAlertVariant variant;
  final String title;
  final String message;

  @override
  Widget build(BuildContext context) {
    final (Color bg, Color accent, IconData icon) = switch (variant) {
      VidyaAlertVariant.info => (
          VidyaColors.primarySoft,
          VidyaColors.primary,
          Icons.info_outline,
        ),
      VidyaAlertVariant.success => (
          VidyaColors.successSoft,
          VidyaColors.success,
          Icons.check_circle_outline,
        ),
      VidyaAlertVariant.warning => (
          VidyaColors.warningSoft,
          VidyaColors.warning,
          Icons.warning_amber_outlined,
        ),
      VidyaAlertVariant.error => (
          VidyaColors.errorSoft,
          VidyaColors.error,
          Icons.error_outline,
        ),
    };

    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(VidyaSpacing.md),
      decoration: BoxDecoration(
        color: bg,
        borderRadius: BorderRadius.circular(VidyaRadii.md),
        border: Border.all(color: accent.withValues(alpha: 0.45)),
      ),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(icon, color: accent, size: 22),
          const SizedBox(width: VidyaSpacing.sm),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  title,
                  style: Theme.of(context).textTheme.titleMedium?.copyWith(
                        color: VidyaColors.textPrimary,
                      ),
                ),
                const SizedBox(height: VidyaSpacing.xs),
                Text(
                  message,
                  style: Theme.of(context).textTheme.bodySmall?.copyWith(
                        color: VidyaColors.textPrimary,
                      ),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

/// Elevated porcelain container matching VidyaSetu Luxury 3D borders and soft depth.
class VidyaCard extends StatelessWidget {
  const VidyaCard({
    super.key,
    required this.child,
    this.padding = const EdgeInsets.all(VidyaSpacing.md),
    this.recessed = false,
    this.borderColor,
  });

  final Widget child;
  final EdgeInsetsGeometry padding;
  final bool recessed;
  final Color? borderColor;

  @override
  Widget build(BuildContext context) {
    return Container(
      width: double.infinity,
      padding: padding,
      decoration: BoxDecoration(
        color: recessed ? VidyaColors.surfaceRecessed : VidyaColors.surface,
        borderRadius: BorderRadius.circular(VidyaRadii.lg),
        border: Border.all(color: borderColor ?? VidyaColors.border),
        boxShadow: recessed ? null : VidyaShadows.cardElevation,
      ),
      child: child,
    );
  }
}

/// Visual boundary pill separating AI-assisted drafts from verified deterministic ledgers.
class VidyaBoundaryBadge extends StatelessWidget {
  const VidyaBoundaryBadge.aiDraft({
    super.key,
    required this.label,
  }) : _isAi = true;

  const VidyaBoundaryBadge.deterministic({
    super.key,
    required this.label,
  }) : _isAi = false;

  final String label;
  final bool _isAi;

  @override
  Widget build(BuildContext context) {
    final Color bg = _isAi ? VidyaColors.warningSoft : VidyaColors.successSoft;
    final Color fg = _isAi ? VidyaColors.warning : VidyaColors.success;
    final IconData icon =
        _isAi ? Icons.auto_awesome_outlined : Icons.verified_user_outlined;

    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
      decoration: BoxDecoration(
        color: bg,
        borderRadius: BorderRadius.circular(VidyaRadii.pill),
        border: Border.all(color: fg.withValues(alpha: 0.45)),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(icon, size: 14, color: fg),
          const SizedBox(width: 6),
          Flexible(
            child: Text(
              label,
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
              style: Theme.of(context).textTheme.labelSmall?.copyWith(
                    color: fg,
                    fontWeight: FontWeight.w700,
                  ),
            ),
          ),
        ],
      ),
    );
  }
}

/// Tactile brushed-titanium Student Pass displaying verified school identity with text-only card code.
class PlatinumStudentPassCard extends StatefulWidget {
  const PlatinumStudentPassCard({
    super.key,
    required this.title,
    required this.eyebrow,
    required this.studentName,
    required this.schoolLabel,
    required this.boardTag,
    required this.admissionLabel,
    required this.admissionNumber,
    required this.cardCodeLabel,
    required this.cardCode,
    required this.verifiedBadgeLabel,
    required this.inspectButtonLabel,
    required this.resetViewButtonLabel,
    this.gradeLabel,
    this.cardCodeKey,
  });

  final String title;
  final String eyebrow;
  final String studentName;
  final String schoolLabel;
  final String boardTag;
  final String admissionLabel;
  final String admissionNumber;
  final String cardCodeLabel;
  final String cardCode;
  final String verifiedBadgeLabel;
  final String inspectButtonLabel;
  final String resetViewButtonLabel;
  final String? gradeLabel;
  final Key? cardCodeKey;

  @override
  State<PlatinumStudentPassCard> createState() => _PlatinumStudentPassCardState();
}

class _PlatinumStudentPassCardState extends State<PlatinumStudentPassCard> {
  bool _tilted = false;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final reduceMotion = MediaQuery.maybeDisableAnimationsOf(context) ?? false;
    final Matrix4 transformMatrix = (_tilted && !reduceMotion)
        ? (Matrix4.identity()
          ..setEntry(3, 2, 0.0012)
          ..rotateX(0.05)
          ..rotateY(-0.07))
        : Matrix4.identity();

    return AnimatedContainer(
      duration: reduceMotion ? Duration.zero : const Duration(milliseconds: 240),
      curve: Curves.easeOutCubic,
      transform: transformMatrix,
      transformAlignment: Alignment.center,
      padding: const EdgeInsets.all(20),
      decoration: BoxDecoration(
        gradient: const LinearGradient(
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
          colors: [
            VidyaColors.platinumTop,
            VidyaColors.platinumMid,
            VidyaColors.platinumBottom,
          ],
        ),
        borderRadius: BorderRadius.circular(VidyaRadii.hero),
        border: Border.all(color: VidyaColors.platinumBorder),
        boxShadow: VidyaShadows.platinumElevation,
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Container(
                width: 36,
                height: 36,
                decoration: BoxDecoration(
                  color: VidyaColors.gold.withValues(alpha: 0.2),
                  borderRadius: BorderRadius.circular(10),
                  border: Border.all(
                    color: VidyaColors.goldBorder.withValues(alpha: 0.5),
                  ),
                ),
                child: const Icon(
                  Icons.verified_user_outlined,
                  size: 18,
                  color: VidyaColors.platinumGoldText,
                ),
              ),
              const SizedBox(width: 10),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      widget.schoolLabel,
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: theme.textTheme.labelLarge?.copyWith(
                        color: Colors.white,
                      ),
                    ),
                    Text(
                      widget.boardTag,
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: theme.textTheme.labelSmall?.copyWith(
                        color: const Color(0xFFCBD5E1),
                      ),
                    ),
                  ],
                ),
              ),
              TextButton(
                style: TextButton.styleFrom(
                  foregroundColor: VidyaColors.platinumGoldText,
                  minimumSize: const Size(0, 36),
                  padding: const EdgeInsets.symmetric(horizontal: 10),
                  shape: RoundedRectangleBorder(
                    borderRadius: BorderRadius.circular(VidyaRadii.pill),
                    side: BorderSide(
                      color: Colors.white.withValues(alpha: 0.25),
                    ),
                  ),
                ),
                onPressed: () => setState(() => _tilted = !_tilted),
                child: Text(
                  _tilted ? widget.resetViewButtonLabel : widget.inspectButtonLabel,
                ),
              ),
            ],
          ),
          const SizedBox(height: VidyaSpacing.md),
          Text(
            widget.eyebrow,
            style: theme.textTheme.labelSmall?.copyWith(
              color: VidyaColors.platinumGoldText,
              letterSpacing: 1.0,
              fontWeight: FontWeight.w700,
            ),
          ),
          const SizedBox(height: 2),
          Row(
            children: [
              Expanded(
                child: Text(
                  widget.studentName,
                  style: theme.textTheme.headlineMedium?.copyWith(
                    color: Colors.white,
                  ),
                ),
              ),
              if (widget.gradeLabel != null)
                Container(
                  padding: const EdgeInsets.symmetric(
                    horizontal: 10,
                    vertical: 4,
                  ),
                  decoration: BoxDecoration(
                    color: Colors.white.withValues(alpha: 0.12),
                    borderRadius: BorderRadius.circular(VidyaRadii.pill),
                  ),
                  child: Text(
                    widget.gradeLabel!,
                    style: theme.textTheme.labelSmall?.copyWith(
                      color: Colors.white,
                      fontWeight: FontWeight.w600,
                    ),
                  ),
                ),
            ],
          ),
          const SizedBox(height: 2),
          Text(
            widget.title,
            style: theme.textTheme.bodySmall?.copyWith(
              color: const Color(0xFF94A3B8),
            ),
          ),
          const SizedBox(height: VidyaSpacing.md),
          Container(
            width: double.infinity,
            padding: const EdgeInsets.all(12),
            decoration: BoxDecoration(
              color: const Color(0x8F0F172A),
              borderRadius: BorderRadius.circular(VidyaRadii.sm),
              border: Border.all(
                color: Colors.white.withValues(alpha: 0.14),
              ),
            ),
            child: Column(
              children: [
                _PlatinumCodeRow(
                  label: widget.admissionLabel,
                  value: widget.admissionNumber,
                ),
                const SizedBox(height: 8),
                _PlatinumCodeRow(
                  valueKey: widget.cardCodeKey,
                  label: widget.cardCodeLabel,
                  value: widget.cardCode,
                ),
              ],
            ),
          ),
          const SizedBox(height: VidyaSpacing.sm),
          Container(
            padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
            decoration: BoxDecoration(
              color: VidyaColors.success.withValues(alpha: 0.25),
              borderRadius: BorderRadius.circular(VidyaRadii.pill),
              border: Border.all(
                color: const Color(0x736EE7B7),
              ),
            ),
            child: Row(
              mainAxisSize: MainAxisSize.min,
              children: [
                const Icon(Icons.shield_outlined, size: 14, color: Color(0xFFA7F3D0)),
                const SizedBox(width: 6),
                Text(
                  widget.verifiedBadgeLabel,
                  style: theme.textTheme.labelSmall?.copyWith(
                    color: const Color(0xFFA7F3D0),
                    fontWeight: FontWeight.w600,
                  ),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

class _PlatinumCodeRow extends StatelessWidget {
  const _PlatinumCodeRow({
    required this.label,
    required this.value,
    this.valueKey,
  });

  final String label;
  final String value;
  final Key? valueKey;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Row(
      mainAxisAlignment: MainAxisAlignment.spaceBetween,
      children: [
        Text(
          label,
          style: theme.textTheme.bodySmall?.copyWith(
            color: const Color(0xFF94A3B8),
          ),
        ),
        const SizedBox(width: VidyaSpacing.sm),
        Flexible(
          child: SelectableText(
            key: valueKey,
            value,
            textAlign: TextAlign.right,
            style: VidyaTypography.tabular(theme.textTheme.titleMedium).copyWith(
              color: Colors.white,
            ),
          ),
        ),
      ],
    );
  }
}

/// Option item for [VidyaSegmentedSelector].
class VidyaSegmentOption<T> {
  const VidyaSegmentOption({
    required this.value,
    required this.label,
    this.icon,
  });

  final T value;
  final String label;
  final IconData? icon;
}

/// Accessible 48dp touch-target segmented selector for roles and login identifier modes.
class VidyaSegmentedSelector<T> extends StatelessWidget {
  const VidyaSegmentedSelector({
    super.key,
    required this.options,
    required this.selected,
    required this.onChanged,
  });

  final List<VidyaSegmentOption<T>> options;
  final T selected;
  final ValueChanged<T> onChanged;

  @override
  Widget build(BuildContext context) {
    return Row(
      children: [
        for (var i = 0; i < options.length; i++) ...[
          if (i > 0) const SizedBox(width: VidyaSpacing.sm),
          Expanded(
            child: _SegmentTile<T>(
              option: options[i],
              isSelected: options[i].value == selected,
              onTap: () => onChanged(options[i].value),
            ),
          ),
        ],
      ],
    );
  }
}

class _SegmentTile<T> extends StatelessWidget {
  const _SegmentTile({
    required this.option,
    required this.isSelected,
    required this.onTap,
  });

  final VidyaSegmentOption<T> option;
  final bool isSelected;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return InkWell(
      onTap: onTap,
      borderRadius: BorderRadius.circular(VidyaRadii.md),
      child: AnimatedContainer(
        duration: const Duration(milliseconds: 120),
        curve: Curves.easeOut,
        constraints: const BoxConstraints(minHeight: VidyaSpacing.minTouchTarget),
        padding: const EdgeInsets.symmetric(
          horizontal: VidyaSpacing.sm,
          vertical: VidyaSpacing.sm,
        ),
        decoration: BoxDecoration(
          color: isSelected ? VidyaColors.primarySoft : VidyaColors.surface,
          borderRadius: BorderRadius.circular(VidyaRadii.md),
          border: Border.all(
            color: isSelected ? VidyaColors.primary : VidyaColors.border,
            width: isSelected ? 1.5 : 1,
          ),
        ),
        child: Row(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            if (option.icon != null) ...[
              Icon(
                option.icon,
                size: 18,
                color: isSelected ? VidyaColors.primary : VidyaColors.textSecondary,
              ),
              const SizedBox(width: 6),
            ],
            Flexible(
              child: Text(
                option.label,
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                style: Theme.of(context).textTheme.labelMedium?.copyWith(
                      color: isSelected ? VidyaColors.primary : VidyaColors.textPrimary,
                    ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

/// Password text field with visibility toggle and disabled third-party keyboard suggestions.
class VidyaPasswordField extends StatefulWidget {
  const VidyaPasswordField({
    super.key,
    required this.controller,
    required this.label,
    this.hintText,
    this.helperText,
    this.validator,
    this.textInputAction = TextInputAction.done,
    this.onFieldSubmitted,
  });

  final TextEditingController controller;
  final String label;
  final String? hintText;
  final String? helperText;
  final String? Function(String?)? validator;
  final TextInputAction textInputAction;
  final ValueChanged<String>? onFieldSubmitted;

  @override
  State<VidyaPasswordField> createState() => _VidyaPasswordFieldState();
}

class _VidyaPasswordFieldState extends State<VidyaPasswordField> {
  bool _obscure = true;

  @override
  Widget build(BuildContext context) {
    return TextFormField(
      controller: widget.controller,
      obscureText: _obscure,
      autocorrect: false,
      enableSuggestions: false,
      textInputAction: widget.textInputAction,
      onFieldSubmitted: widget.onFieldSubmitted,
      validator: widget.validator,
      decoration: InputDecoration(
        labelText: widget.label,
        hintText: widget.hintText,
        helperText: widget.helperText,
        helperMaxLines: 2,
        suffixIcon: IconButton(
          onPressed: () => setState(() => _obscure = !_obscure),
          tooltip: _obscure ? 'Show password' : 'Hide password',
          icon: Icon(
            _obscure ? Icons.visibility_outlined : Icons.visibility_off_outlined,
          ),
        ),
      ),
    );
  }
}
