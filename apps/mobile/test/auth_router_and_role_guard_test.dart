// Unit tests for role-isolated routing, wrong-portal blocking, and student consent gate transitions.

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:schoolsync_mobile/core/config/app_config.dart';
import 'package:schoolsync_mobile/core/network/api_error.dart';
import 'package:schoolsync_mobile/core/storage/token_store.dart';
import 'package:schoolsync_mobile/features/auth/application/auth_controller.dart';
import 'package:schoolsync_mobile/features/auth/data/auth_repository.dart';
import 'package:schoolsync_mobile/features/auth/domain/auth_models.dart';
import 'package:schoolsync_mobile/routing/app_router.dart';

class _FakeAuthRepository implements AuthRepository {
  int logoutCalls = 0;
  String? lastLoggedOutRefresh;
  MeResponse? meResult;
  ApiError? meError;

  @override
  Future<void> logout(String? refreshToken) async {
    logoutCalls += 1;
    lastLoggedOutRefresh = refreshToken;
  }

  @override
  Future<MeResponse> fetchMe() async {
    if (meError != null) {
      throw meError!;
    }
    return meResult!;
  }

  @override
  dynamic noSuchMethod(Invocation invocation) => super.noSuchMethod(invocation);
}

AuthUser _user(UserRole role) => AuthUser(
      id: 'u1',
      schoolId: role == UserRole.superAdmin ? null : 's1',
      role: role,
      fullName: 'Test User',
      mustChangePassword: false,
    );

void main() {
  group('evaluateRouteRedirect', () {
    test('routes unauthenticated users away from protected portals', () {
      const state = AuthState.unauthenticated();
      expect(evaluateRouteRedirect(authState: state, locationPath: '/teacher/today'), '/login');
      expect(evaluateRouteRedirect(authState: state, locationPath: '/parent/home'), '/login');
      expect(evaluateRouteRedirect(authState: state, locationPath: '/parent/attendance'), '/login');
      expect(evaluateRouteRedirect(authState: state, locationPath: '/parent/consents'), '/login');
      expect(evaluateRouteRedirect(authState: state, locationPath: '/student/today'), '/login');
      expect(evaluateRouteRedirect(authState: state, locationPath: '/student/attendance'), '/login');
      expect(evaluateRouteRedirect(authState: state, locationPath: '/account'), '/login');
      expect(evaluateRouteRedirect(authState: state, locationPath: '/activate-student'), isNull);
      expect(evaluateRouteRedirect(authState: state, locationPath: '/accept-invite'), isNull);
      expect(evaluateRouteRedirect(authState: state, locationPath: '/forgot-password'), isNull);
      expect(evaluateRouteRedirect(authState: state, locationPath: '/reset-password'), isNull);
      expect(
        evaluateRouteRedirect(authState: state, locationPath: '/redeem-assisted-reset'),
        isNull,
      );
    });

    test('isolates Teacher, Parent, and Student from each other portals', () {
      final teacherState = AuthState.authenticated(user: _user(UserRole.teacher));
      expect(
        evaluateRouteRedirect(authState: teacherState, locationPath: '/parent/home'),
        '/teacher/today',
      );
      expect(
        evaluateRouteRedirect(authState: teacherState, locationPath: '/parent/attendance'),
        '/teacher/today',
      );
      expect(
        evaluateRouteRedirect(authState: teacherState, locationPath: '/parent/consents'),
        '/teacher/today',
      );
      expect(
        evaluateRouteRedirect(authState: teacherState, locationPath: '/student/today'),
        '/teacher/today',
      );
      expect(
        evaluateRouteRedirect(authState: teacherState, locationPath: '/student/attendance'),
        '/teacher/today',
      );
      expect(evaluateRouteRedirect(authState: teacherState, locationPath: '/teacher/today'), isNull);
      expect(evaluateRouteRedirect(authState: teacherState, locationPath: '/account'), isNull);

      final parentState = AuthState.authenticated(user: _user(UserRole.parent));
      expect(
        evaluateRouteRedirect(authState: parentState, locationPath: '/teacher/today'),
        '/parent/home',
      );
      expect(
        evaluateRouteRedirect(authState: parentState, locationPath: '/student/today'),
        '/parent/home',
      );
      expect(
        evaluateRouteRedirect(authState: parentState, locationPath: '/student/attendance'),
        '/parent/home',
      );
      expect(evaluateRouteRedirect(authState: parentState, locationPath: '/parent/attendance'), isNull);
      expect(evaluateRouteRedirect(authState: parentState, locationPath: '/parent/consents'), isNull);

      final studentState = AuthState.authenticated(user: _user(UserRole.student));
      expect(
        evaluateRouteRedirect(authState: studentState, locationPath: '/teacher/today'),
        '/student/today',
      );
      expect(
        evaluateRouteRedirect(authState: studentState, locationPath: '/parent/home'),
        '/student/today',
      );
      expect(
        evaluateRouteRedirect(authState: studentState, locationPath: '/parent/consents'),
        '/student/today',
      );
      expect(evaluateRouteRedirect(authState: studentState, locationPath: '/student/attendance'), isNull);
    });
  });

  group('AuthController security guards', () {
    test('blocks SCHOOL_ADMIN and SUPER_ADMIN logins, revokes token, and wipes storage', () async {
      final storage = InMemorySecureStorage();
      final repo = _FakeAuthRepository();

      final container = ProviderContainer(
        overrides: [
          appConfigProvider.overrideWithValue(
            const AppConfig(apiBaseUrl: 'https://api.example.com', appEnv: 'test'),
          ),
          secureStorageProvider.overrideWithValue(storage),
          authRepositoryProvider.overrideWithValue(repo),
        ],
      );
      addTearDown(container.dispose);

      await container.read(authControllerProvider.notifier).completeLogin(
            TokenSessionResponse(
              accessToken: 'admin_jwt',
              expiresIn: 900,
              refreshToken: 'admin_refresh_token',
              user: _user(UserRole.schoolAdmin),
            ),
          );

      final authState = container.read(authControllerProvider);
      expect(authState.status, AuthStatus.wrongPortal);
      expect(repo.logoutCalls, 1);
      expect(repo.lastLoggedOutRefresh, 'admin_refresh_token');
      expect(await container.read(tokenStoreProvider).readRefreshToken(), isNull);
      expect(container.read(tokenStoreProvider).accessToken, isNull);
    });

    test('moves student to consentBlocked and clears tokens when /me returns CONSENT_REQUIRED',
        () async {
      final storage = InMemorySecureStorage();
      final repo = _FakeAuthRepository()
        ..meError = const ApiError(
          statusCode: 403,
          code: 'CONSENT_REQUIRED',
          message: 'Parental DATA_PROCESSING consent is missing or revoked.',
        );

      final container = ProviderContainer(
        overrides: [
          appConfigProvider.overrideWithValue(
            const AppConfig(apiBaseUrl: 'https://api.example.com', appEnv: 'test'),
          ),
          secureStorageProvider.overrideWithValue(storage),
          authRepositoryProvider.overrideWithValue(repo),
        ],
      );
      addTearDown(container.dispose);

      await container.read(authControllerProvider.notifier).completeLogin(
            TokenSessionResponse(
              accessToken: 'student_jwt',
              expiresIn: 900,
              refreshToken: 'student_refresh_token',
              user: _user(UserRole.student),
            ),
          );

      final authState = container.read(authControllerProvider);
      expect(authState.status, AuthStatus.consentBlocked);
      expect(await container.read(tokenStoreProvider).readRefreshToken(), isNull);
      expect(container.read(tokenStoreProvider).accessToken, isNull);
    });
  });
}
