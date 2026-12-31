// Parent API repository for Fees & Receipts, Raise & Track Concerns, and Trust Dashboard SLAs.

import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_error.dart';
import '../../auth/application/auth_controller.dart';
import '../domain/trust_ops_models.dart';

abstract interface class ParentTrustOpsRepository {
  Future<ParentChildFeesSummary> fetchChildFees({required String studentId});

  Future<FeePaymentReceiptDetail> fetchReceiptDetail({required String paymentId});

  Future<ConcernListResponse> fetchChildConcerns({
    required String studentId,
    ConcernStatus? status,
    int limit = 20,
    int offset = 0,
  });

  Future<ConcernDetailResponse> fetchConcernDetail({required String concernId});

  Future<ConcernDetailResponse> createChildConcern({
    required String studentId,
    required ConcernCategory category,
    required String subject,
    required String messageText,
    String? attachmentKey,
  });

  Future<TrustDashboardScorecard> fetchTrustDashboard({required String studentId});
}

class DioParentTrustOpsRepository implements ParentTrustOpsRepository {
  const DioParentTrustOpsRepository(this._dio);

  final Dio _dio;

  @override
  Future<ParentChildFeesSummary> fetchChildFees({required String studentId}) async {
    try {
      final res = await _dio.get<Map<String, dynamic>>(
        '/api/v1/parent/children/$studentId/fees',
        options: Options(extra: const {'requiresAuth': true}),
      );
      return ParentChildFeesSummary.fromJson(res.data!);
    } on DioException catch (err) {
      throw ApiError.fromDioException(err);
    }
  }

  @override
  Future<FeePaymentReceiptDetail> fetchReceiptDetail({
    required String paymentId,
  }) async {
    try {
      final res = await _dio.get<Map<String, dynamic>>(
        '/api/v1/parent/fee-payments/$paymentId/receipt',
        options: Options(extra: const {'requiresAuth': true}),
      );
      return FeePaymentReceiptDetail.fromJson(res.data!);
    } on DioException catch (err) {
      throw ApiError.fromDioException(err);
    }
  }

  @override
  Future<ConcernListResponse> fetchChildConcerns({
    required String studentId,
    ConcernStatus? status,
    int limit = 20,
    int offset = 0,
  }) async {
    try {
      final res = await _dio.get<Map<String, dynamic>>(
        '/api/v1/parent/children/$studentId/concerns',
        queryParameters: {
          if (status != null) 'status': status.apiValue,
          'limit': limit,
          'offset': offset,
        },
        options: Options(extra: const {'requiresAuth': true}),
      );
      return ConcernListResponse.fromJson(res.data!);
    } on DioException catch (err) {
      throw ApiError.fromDioException(err);
    }
  }

  @override
  Future<ConcernDetailResponse> fetchConcernDetail({required String concernId}) async {
    try {
      final res = await _dio.get<Map<String, dynamic>>(
        '/api/v1/parent/concerns/$concernId',
        options: Options(extra: const {'requiresAuth': true}),
      );
      return ConcernDetailResponse.fromJson(res.data!);
    } on DioException catch (err) {
      throw ApiError.fromDioException(err);
    }
  }

  @override
  Future<ConcernDetailResponse> createChildConcern({
    required String studentId,
    required ConcernCategory category,
    required String subject,
    required String messageText,
    String? attachmentKey,
  }) async {
    try {
      final res = await _dio.post<Map<String, dynamic>>(
        '/api/v1/parent/children/$studentId/concerns',
        data: {
          'category': category.apiValue,
          'subject': subject.trim(),
          'message_text': messageText.trim(),
          if (attachmentKey != null && attachmentKey.trim().isNotEmpty)
            'attachment_key': attachmentKey.trim(),
        },
        options: Options(extra: const {'requiresAuth': true}),
      );
      return ConcernDetailResponse.fromJson(res.data!);
    } on DioException catch (err) {
      throw ApiError.fromDioException(err);
    }
  }

  @override
  Future<TrustDashboardScorecard> fetchTrustDashboard({required String studentId}) async {
    try {
      final res = await _dio.get<Map<String, dynamic>>(
        '/api/v1/parent/children/$studentId/trust-dashboard',
        options: Options(extra: const {'requiresAuth': true}),
      );
      return TrustDashboardScorecard.fromJson(res.data!);
    } on DioException catch (err) {
      throw ApiError.fromDioException(err);
    }
  }
}

final parentTrustOpsRepositoryProvider = Provider<ParentTrustOpsRepository>((ref) {
  final bundle = ref.watch(apiClientBundleProvider);
  return DioParentTrustOpsRepository(bundle.dio);
});
