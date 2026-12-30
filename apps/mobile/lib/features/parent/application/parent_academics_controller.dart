// Repository and Riverpod controllers for Parent Homework, Quizzes, and Report Cards.

import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_error.dart';
import '../../auth/application/auth_controller.dart';
import '../domain/parent_academics_models.dart';

abstract interface class ParentAcademicsRepository {
  Future<ParentChildAcademics> fetchChildAcademics({required String studentId});
}

class DioParentAcademicsRepository implements ParentAcademicsRepository {
  const DioParentAcademicsRepository(this._dio);

  final Dio _dio;

  @override
  Future<ParentChildAcademics> fetchChildAcademics({required String studentId}) async {
    try {
      final res = await _dio.get<Map<String, dynamic>>(
        '/api/v1/parent/children/$studentId/academics',
        options: Options(extra: const {'requiresAuth': true}),
      );
      return ParentChildAcademics.fromJson(res.data!);
    } on DioException catch (err) {
      throw ApiError.fromDioException(err);
    }
  }
}

final parentAcademicsRepositoryProvider = Provider<ParentAcademicsRepository>((ref) {
  final bundle = ref.watch(apiClientBundleProvider);
  return DioParentAcademicsRepository(bundle.dio);
});

abstract interface class ParentReportCardRepository {
  Future<ParentReportCard> fetchReportCard({required String studentId});
}

class DioParentReportCardRepository implements ParentReportCardRepository {
  const DioParentReportCardRepository(this._dio);

  final Dio _dio;

  @override
  Future<ParentReportCard> fetchReportCard({required String studentId}) async {
    try {
      final res = await _dio.get<Map<String, dynamic>>(
        '/api/v1/parent/children/$studentId/report-card',
        options: Options(extra: const {'requiresAuth': true}),
      );
      return ParentReportCard.fromJson(res.data!);
    } on DioException catch (err) {
      throw ApiError.fromDioException(err);
    }
  }
}

final parentReportCardRepositoryProvider = Provider<ParentReportCardRepository>((ref) {
  final bundle = ref.watch(apiClientBundleProvider);
  return DioParentReportCardRepository(bundle.dio);
});

const _unset = Object();

class ParentChildAcademicsState {
  const ParentChildAcademicsState({
    this.isLoading = false,
    this.data,
    this.errorMessage,
  });

  final bool isLoading;
  final ParentChildAcademics? data;
  final String? errorMessage;

  ParentChildAcademicsState copyWith({
    bool? isLoading,
    Object? data = _unset,
    Object? errorMessage = _unset,
  }) {
    return ParentChildAcademicsState(
      isLoading: isLoading ?? this.isLoading,
      data: identical(data, _unset) ? this.data : data as ParentChildAcademics?,
      errorMessage:
          identical(errorMessage, _unset) ? this.errorMessage : errorMessage as String?,
    );
  }
}

class ParentChildAcademicsController
    extends StateNotifier<ParentChildAcademicsState> {
  ParentChildAcademicsController(this._repo, this.studentId)
      : super(const ParentChildAcademicsState()) {
    load();
  }

  final ParentAcademicsRepository _repo;
  final String studentId;

  Future<void> load() async {
    state = state.copyWith(isLoading: true, errorMessage: null);
    try {
      final data = await _repo.fetchChildAcademics(studentId: studentId);
      state = state.copyWith(isLoading: false, data: data, errorMessage: null);
    } on ApiError catch (err) {
      state = state.copyWith(isLoading: false, errorMessage: formatFriendlyApiError(err));
    } catch (_) {
      state = state.copyWith(
        isLoading: false,
        errorMessage: 'Unable to load child homework details.',
      );
    }
  }
}

final parentChildAcademicsControllerProvider = StateNotifierProvider.autoDispose
    .family<ParentChildAcademicsController, ParentChildAcademicsState, String>(
  (ref, studentId) => ParentChildAcademicsController(
    ref.watch(parentAcademicsRepositoryProvider),
    studentId,
  ),
);

class ParentReportCardState {
  const ParentReportCardState({
    this.isLoading = false,
    this.reportCard,
    this.errorMessage,
  });

  final bool isLoading;
  final ParentReportCard? reportCard;
  final String? errorMessage;

  ParentReportCardState copyWith({
    bool? isLoading,
    Object? reportCard = _unset,
    Object? errorMessage = _unset,
  }) {
    return ParentReportCardState(
      isLoading: isLoading ?? this.isLoading,
      reportCard:
          identical(reportCard, _unset) ? this.reportCard : reportCard as ParentReportCard?,
      errorMessage:
          identical(errorMessage, _unset) ? this.errorMessage : errorMessage as String?,
    );
  }
}

class ParentReportCardController extends StateNotifier<ParentReportCardState> {
  ParentReportCardController(this._repo, this.studentId)
      : super(const ParentReportCardState()) {
    load();
  }

  final ParentReportCardRepository _repo;
  final String studentId;

  Future<void> load() async {
    state = state.copyWith(isLoading: true, errorMessage: null);
    try {
      final report = await _repo.fetchReportCard(studentId: studentId);
      state = state.copyWith(isLoading: false, reportCard: report, errorMessage: null);
    } on ApiError catch (err) {
      state = state.copyWith(isLoading: false, errorMessage: formatFriendlyApiError(err));
    } catch (_) {
      state = state.copyWith(
        isLoading: false,
        errorMessage: 'Unable to load report card right now.',
      );
    }
  }
}

final parentReportCardControllerProvider = StateNotifierProvider.autoDispose
    .family<ParentReportCardController, ParentReportCardState, String>(
  (ref, studentId) => ParentReportCardController(
    ref.watch(parentReportCardRepositoryProvider),
    studentId,
  ),
);
