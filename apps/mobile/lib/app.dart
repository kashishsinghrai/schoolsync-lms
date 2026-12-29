// Root VidyaSetu application widget managing theme, l10n, router, and resume refresh lifecycle.

import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'core/theme/vidya_theme.dart';
import 'features/auth/application/auth_controller.dart';
import 'l10n/app_localizations.dart';
import 'routing/app_router.dart';

/// Root MaterialApp configured with VidyaSetu light palette, local fonts, and role routing.
class VidyaSetuApp extends ConsumerStatefulWidget {
  const VidyaSetuApp({super.key, this.triggerInitialRestore = true});

  /// Enables cold-start refresh on startup; tests can override auth state directly when false.
  final bool triggerInitialRestore;

  @override
  ConsumerState<VidyaSetuApp> createState() => _VidyaSetuAppState();
}

class _VidyaSetuAppState extends ConsumerState<VidyaSetuApp> with WidgetsBindingObserver {
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    if (widget.triggerInitialRestore) {
      Future.microtask(() {
        if (mounted) {
          ref.read(authControllerProvider.notifier).restoreSession();
        }
      });
    }
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    super.dispose();
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state == AppLifecycleState.resumed) {
      ref.read(authControllerProvider.notifier).refreshOnResume();
    }
  }

  @override
  Widget build(BuildContext context) {
    final router = ref.watch(appRouterProvider);
    return MaterialApp.router(
      title: 'VidyaSetu',
      debugShowCheckedModeBanner: false,
      theme: buildVidyaTheme(),
      routerConfig: router,
      localizationsDelegates: AppLocalizations.localizationsDelegates,
      supportedLocales: AppLocalizations.supportedLocales,
    );
  }
}
