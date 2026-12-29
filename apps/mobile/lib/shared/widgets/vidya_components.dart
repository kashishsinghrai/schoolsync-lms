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

/// Flat surface card matching Stitch 1px outline containers.
class VidyaCard extends StatelessWidget {
  const VidyaCard({
    super.key,
    required this.child,
    this.padding = const EdgeInsets.all(VidyaSpacing.md),
  });

  final Widget child;
  final EdgeInsetsGeometry padding;

  @override
  Widget build(BuildContext context) {
    return Container(
      width: double.infinity,
      padding: padding,
      decoration: BoxDecoration(
        color: VidyaColors.surface,
        borderRadius: BorderRadius.circular(VidyaRadii.lg),
        border: Border.all(color: VidyaColors.border),
      ),
      child: child,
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
