// Pluggable on-device translation interface reserving a clean hook for future ML Kit translation.

import 'package:flutter_riverpod/flutter_riverpod.dart';

/// Translates dynamic staff remarks or concern replies on-device without network side effects.
abstract interface class DynamicTextTranslator {
  Future<String> translate(
    String text, {
    required String targetLanguageCode,
    String sourceLanguageCode = 'en',
  });
}

/// Default no-op translator keeping original staff wording intact until offline models ship.
class PassThroughDynamicTextTranslator implements DynamicTextTranslator {
  const PassThroughDynamicTextTranslator();

  @override
  Future<String> translate(
    String text, {
    required String targetLanguageCode,
    String sourceLanguageCode = 'en',
  }) async {
    return text;
  }
}

final dynamicTranslatorProvider = Provider<DynamicTextTranslator>((ref) {
  return const PassThroughDynamicTextTranslator();
});
