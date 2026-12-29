// Persistent user-language controller backed by SharedPreferences with English fallback.

import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'locale_registry.dart';

/// Persistence contract for storing a user's selected interface language code.
abstract interface class LocalePreferenceStore {
  Future<String?> readPreferredLocaleCode();
  Future<void> writePreferredLocaleCode(String languageCode);
}

/// SharedPreferences-backed locale store ignoring channel unavailability in headless tests.
class SharedPreferencesLocaleStore implements LocalePreferenceStore {
  static const String storageKey = 'vidyasetu_preferred_locale';

  @override
  Future<String?> readPreferredLocaleCode() async {
    try {
      final prefs = await SharedPreferences.getInstance();
      return prefs.getString(storageKey);
    } on MissingPluginException {
      return null;
    }
  }

  @override
  Future<void> writePreferredLocaleCode(String languageCode) async {
    try {
      final prefs = await SharedPreferences.getInstance();
      await prefs.setString(storageKey, languageCode);
    } on MissingPluginException {
      // Ignore gracefully in isolated widget tests without platform channels registered.
    }
  }
}

/// In-memory locale preference store for pure unit tests.
class InMemoryLocaleStore implements LocalePreferenceStore {
  InMemoryLocaleStore([this._storedCode]);

  String? _storedCode;

  @override
  Future<String?> readPreferredLocaleCode() async => _storedCode;

  @override
  Future<void> writePreferredLocaleCode(String languageCode) async {
    _storedCode = languageCode;
  }
}

/// Current active locale metadata loaded into `MaterialApp.router`.
class LocaleState {
  const LocaleState({
    required this.entry,
    required this.isLoaded,
  });

  const LocaleState.initial()
      : entry = LocaleRegistry.defaultEntry,
        isLoaded = false;

  final SupportedLocaleEntry entry;
  final bool isLoaded;

  Locale get locale => entry.locale;
  String get languageCode => entry.languageCode;
}

/// Coordinates startup locale restoration and live in-app language switching.
class LocaleController extends StateNotifier<LocaleState> {
  LocaleController(this._store) : super(const LocaleState.initial());

  final LocalePreferenceStore _store;
  bool _hasExplicitSelection = false;

  /// Loads any saved language preference cleanly without overwriting recent user choices.
  Future<void> loadSavedLocale() async {
    final savedCode = await _store.readPreferredLocaleCode();
    if (!mounted || _hasExplicitSelection) {
      return;
    }
    state = LocaleState(
      entry: LocaleRegistry.resolve(savedCode),
      isLoaded: true,
    );
  }

  /// Switches the active locale immediately and persists the choice for future launches.
  Future<void> selectLanguage(String languageCode) async {
    _hasExplicitSelection = true;
    final resolved = LocaleRegistry.resolve(languageCode);
    state = LocaleState(entry: resolved, isLoaded: true);
    await _store.writePreferredLocaleCode(resolved.languageCode);
  }
}

/// Provides the non-sensitive SharedPreferences store used across launches.
final localeStoreProvider = Provider<LocalePreferenceStore>((ref) {
  return SharedPreferencesLocaleStore();
});

/// Provides the active UI language controller defaulted safely to English.
final localeControllerProvider =
    StateNotifierProvider<LocaleController, LocaleState>((ref) {
  final store = ref.watch(localeStoreProvider);
  final controller = LocaleController(store);
  controller.loadSavedLocale();
  return controller;
});
