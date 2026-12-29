// Authentication state provider, cold-start session restore, role enforcement, and sign-out cleanup.

import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/config/app_config.dart';
import '../../../core/network/api_client.dart';
import '../../../core/network/api_error.dart';
import '../../../core/network/auth_interceptor.dart';
import '../../../core/storage/token_store.dart';
import '../data/auth_repository.dart';
import '../domain/auth_models.dart';

/// Current authentication status governing mobile router redirects.
enum AuthStatus {
  initializing,
  unauthenticated,
  authenticated,
  wrongPortal,
  consentBlocked,
}

/// Immutable auth state shared across routing guards and role shells.
class AuthState {
  const AuthState({
    required this.status,
    this.user,
    this.school,
    this.studentProfile,
    this.noticeMessage,
  });

  const AuthState.initializing() : this(status: AuthStatus.initializing);

  const AuthState.unauthenticated({String? noticeMessage})
      : this(status: AuthStatus.unauthenticated, noticeMessage: noticeMessage);

  const AuthState.wrongPortal({String? noticeMessage})
      : this(status: AuthStatus.wrongPortal, noticeMessage: noticeMessage);

  const AuthState.consentBlocked({String? noticeMessage})
      : this(status: AuthStatus.consentBlocked, noticeMessage: noticeMessage);

  const AuthState.authenticated({
    required AuthUser user,
    AuthSchool? school,
    StudentProfileSummary? studentProfile,
  }) : this(
          status: AuthStatus.authenticated,
          user: user,
          school: school,
          studentProfile: studentProfile,
        );

  final AuthStatus status;
  final AuthUser? user;
  final AuthSchool? school;
  final StudentProfileSummary? studentProfile;
  final String? noticeMessage;
}

final appConfigProvider = Provider<AppConfig>((ref) {
  return AppConfig.fromEnvironment();
});

final secureStorageProvider = Provider<SecureKeyValueStorage>((ref) {
  return FlutterSecureKeyValueStorage();
});

final tokenStoreProvider = Provider<TokenStore>((ref) {
  return TokenStore(ref.watch(secureStorageProvider));
});

final apiClientBundleProvider = Provider<ApiClientBundle>((ref) {
  return ApiClientBundle.create(
    config: ref.watch(appConfigProvider),
    tokenStore: ref.watch(tokenStoreProvider),
  );
});

final authRepositoryProvider = Provider<AuthRepository>((ref) {
  return DioAuthRepository(ref.watch(apiClientBundleProvider).dio);
});

/// Coordinates login, single-flight session restore, wrong-role block, and clean logout.
class AuthController extends Notifier<AuthState> {
  bool _hooksBound = false;

  TokenStore get _tokenStore => ref.read(tokenStoreProvider);
  AuthSessionCoordinator get _coordinator => ref.read(apiClientBundleProvider).coordinator;
  AuthRepository get _repository => ref.read(authRepositoryProvider);

  @override
  AuthState build() {
    if (!_hooksBound) {
      _hooksBound = true;
      _coordinator.setLifecycleHooks(
        onSessionRefreshed: _handleSessionRefreshed,
        onSessionInvalidated: _handleSessionInvalidated,
      );
    }
    return const AuthState.initializing();
  }

  void _handleSessionRefreshed(TokenSessionResponse session) {
    if (!session.user.role.isMobileSupported) {
      return;
    }
    state = AuthState.authenticated(
      user: session.user,
      school: session.school,
      studentProfile: state.studentProfile,
    );
  }

  void _handleSessionInvalidated(
    String errorCode,
    String message,
    UserRole? role,
  ) {
    if (role != null && role.isAdminWebOnly) {
      state = AuthState.wrongPortal(noticeMessage: message);
      return;
    }
    if (errorCode == 'CONSENT_REQUIRED') {
      state = AuthState.consentBlocked(noticeMessage: message);
      return;
    }
    state = AuthState.unauthenticated(noticeMessage: message);
  }

  /// Restores an existing session on cold launch without leaking stored tokens on network failure.
  Future<void> restoreSession() async {
    final storedRefresh = await _tokenStore.readRefreshToken();
    if (storedRefresh == null) {
      state = const AuthState.unauthenticated();
      return;
    }

    final refreshed = await _coordinator.singleFlightRefresh();
    if (refreshed == null) {
      // Preserve wrongPortal / consentBlocked states if interceptor already set them.
      if (state.status == AuthStatus.initializing) {
        final stillHasRefresh = await _tokenStore.readRefreshToken() != null;
        state = AuthState.unauthenticated(
          noticeMessage: stillHasRefresh
              ? 'Could not reconnect to restore your session. Sign in when online.'
              : null,
        );
      }
      return;
    }

    await _hydrateAuthenticatedSession(refreshed);
  }

  /// Refreshes near-expired credentials when the app returns to foreground.
  Future<void> refreshOnResume() async {
    if (state.status != AuthStatus.authenticated) {
      return;
    }
    if (_tokenStore.isAccessTokenExpiringSoon()) {
      await _coordinator.singleFlightRefresh();
    }
  }

  /// Validates and activates an authenticated login session, blocking web-only admin roles.
  Future<void> completeLogin(TokenSessionResponse session) async {
    if (!session.user.role.isMobileSupported) {
      try {
        await _repository.logout(session.refreshToken);
      } catch (_) {
        // Best-effort server family revocation; always clear local storage below.
      } finally {
        await _tokenStore.clearAll();
      }
      state = AuthState.wrongPortal(
        noticeMessage:
            'This account uses an administrator role. Please sign in on the VidyaSetu web portal.',
      );
      return;
    }

    await _tokenStore.saveSession(
      accessToken: session.accessToken,
      expiresInSeconds: session.expiresIn,
      refreshToken: session.refreshToken,
    );
    await _hydrateAuthenticatedSession(session);
  }

  Future<void> _hydrateAuthenticatedSession(TokenSessionResponse session) async {
    StudentProfileSummary? studentProfile;
    AuthUser activeUser = session.user;
    AuthSchool? activeSchool = session.school;

    if (session.user.role == UserRole.student) {
      try {
        final me = await _repository.fetchMe();
        activeUser = me.user;
        activeSchool = me.school ?? activeSchool;
        studentProfile = me.studentProfile;
      } on ApiError catch (err) {
        if (err.code == 'CONSENT_REQUIRED') {
          await _tokenStore.clearAll();
          state = AuthState.consentBlocked(
            noticeMessage: formatFriendlyApiError(err),
          );
          return;
        }
        // Keep base login session if `/me` failed transiently due to connectivity.
      } catch (_) {
        // Non-terminal startup fetch failure must not discard valid fresh login tokens.
      }
    }

    state = AuthState.authenticated(
      user: activeUser,
      school: activeSchool,
      studentProfile: studentProfile,
    );
  }

  /// Clears any pending banner notice after returning to the login view.
  void acknowledgeNoticeAndReturnToSignIn() {
    state = const AuthState.unauthenticated();
  }

  /// Signs out the current device cleanly, clearing secure storage even if offline.
  Future<void> signOut() async {
    final refreshToken = await _tokenStore.readRefreshToken();
    try {
      await _repository.logout(refreshToken);
    } catch (_) {
      // Offline logout must still wipe local credentials so device handoff stays safe.
    } finally {
      await _tokenStore.clearAll();
      state = const AuthState.unauthenticated();
    }
  }

  /// Revokes sessions across all devices and wipes local credentials.
  Future<void> signOutEverywhere() async {
    try {
      await _repository.logoutAll();
    } finally {
      await _tokenStore.clearAll();
      state = const AuthState.unauthenticated(
        noticeMessage: 'Signed out from all devices.',
      );
    }
  }
}

final authControllerProvider = NotifierProvider<AuthController, AuthState>(
  AuthController.new,
);
