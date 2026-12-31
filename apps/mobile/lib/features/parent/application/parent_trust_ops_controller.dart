// Riverpod controllers managing Parent Fees & Receipts, Concerns, and Trust Dashboard state.

import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_error.dart';
import '../../../shared/attachments/attachment_models.dart';
import '../data/parent_trust_ops_repository.dart';
import '../domain/trust_ops_models.dart';

const _unset = Object();

class ParentFeesState {
  const ParentFeesState({
    this.isLoading = false,
    this.isConsentBlocked = false,
    this.summary,
    this.activeReceipt,
    this.isLoadingReceipt = false,
    this.errorMessage,
  });

  final bool isLoading;
  final bool isConsentBlocked;
  final ParentChildFeesSummary? summary;
  final FeePaymentReceiptDetail? activeReceipt;
  final bool isLoadingReceipt;
  final String? errorMessage;

  ParentFeesState copyWith({
    bool? isLoading,
    bool? isConsentBlocked,
    Object? summary = _unset,
    Object? activeReceipt = _unset,
    bool? isLoadingReceipt,
    Object? errorMessage = _unset,
  }) {
    return ParentFeesState(
      isLoading: isLoading ?? this.isLoading,
      isConsentBlocked: isConsentBlocked ?? this.isConsentBlocked,
      summary: identical(summary, _unset)
          ? this.summary
          : summary as ParentChildFeesSummary?,
      activeReceipt: identical(activeReceipt, _unset)
          ? this.activeReceipt
          : activeReceipt as FeePaymentReceiptDetail?,
      isLoadingReceipt: isLoadingReceipt ?? this.isLoadingReceipt,
      errorMessage: identical(errorMessage, _unset)
          ? this.errorMessage
          : errorMessage as String?,
    );
  }
}

class ParentFeesController extends StateNotifier<ParentFeesState> {
  ParentFeesController(this._repo, this.studentId)
      : super(const ParentFeesState()) {
    load();
  }

  final ParentTrustOpsRepository _repo;
  final String studentId;

  Future<void> load() async {
    state = state.copyWith(
      isLoading: true,
      isConsentBlocked: false,
      errorMessage: null,
    );
    try {
      final summary = await _repo.fetchChildFees(studentId: studentId);
      state = state.copyWith(isLoading: false, summary: summary, errorMessage: null);
    } on ApiError catch (err) {
      if (err.code == 'CONSENT_REQUIRED') {
        state = state.copyWith(
          isLoading: false,
          isConsentBlocked: true,
          summary: null,
          errorMessage: null,
        );
        return;
      }
      state = state.copyWith(
        isLoading: false,
        errorMessage: formatFriendlyApiError(err),
      );
    } catch (_) {
      state = state.copyWith(
        isLoading: false,
        errorMessage: 'Unable to load child fee details right now.',
      );
    }
  }

  Future<FeePaymentReceiptDetail?> fetchReceipt(String paymentId) async {
    state = state.copyWith(isLoadingReceipt: true, errorMessage: null);
    try {
      final receipt = await _repo.fetchReceiptDetail(paymentId: paymentId);
      state = state.copyWith(isLoadingReceipt: false, activeReceipt: receipt);
      return receipt;
    } on ApiError catch (err) {
      state = state.copyWith(
        isLoadingReceipt: false,
        errorMessage: formatFriendlyApiError(err),
      );
      return null;
    } catch (_) {
      state = state.copyWith(
        isLoadingReceipt: false,
        errorMessage: 'Unable to load payment receipt right now.',
      );
      return null;
    }
  }
}

final parentFeesControllerProvider = StateNotifierProvider.autoDispose
    .family<ParentFeesController, ParentFeesState, String>(
  (ref, studentId) => ParentFeesController(
    ref.watch(parentTrustOpsRepositoryProvider),
    studentId,
  ),
);

class ParentConcernsState {
  const ParentConcernsState({
    this.isLoading = false,
    this.isSubmitting = false,
    this.isConsentBlocked = false,
    this.filterStatus,
    this.list,
    this.selectedDetail,
    this.isLoadingDetail = false,
    this.errorMessage,
  });

  final bool isLoading;
  final bool isSubmitting;
  final bool isConsentBlocked;
  final ConcernStatus? filterStatus;
  final ConcernListResponse? list;
  final ConcernDetailResponse? selectedDetail;
  final bool isLoadingDetail;
  final String? errorMessage;

  ParentConcernsState copyWith({
    bool? isLoading,
    bool? isSubmitting,
    bool? isConsentBlocked,
    Object? filterStatus = _unset,
    Object? list = _unset,
    Object? selectedDetail = _unset,
    bool? isLoadingDetail,
    Object? errorMessage = _unset,
  }) {
    return ParentConcernsState(
      isLoading: isLoading ?? this.isLoading,
      isSubmitting: isSubmitting ?? this.isSubmitting,
      isConsentBlocked: isConsentBlocked ?? this.isConsentBlocked,
      filterStatus: identical(filterStatus, _unset)
          ? this.filterStatus
          : filterStatus as ConcernStatus?,
      list: identical(list, _unset) ? this.list : list as ConcernListResponse?,
      selectedDetail: identical(selectedDetail, _unset)
          ? this.selectedDetail
          : selectedDetail as ConcernDetailResponse?,
      isLoadingDetail: isLoadingDetail ?? this.isLoadingDetail,
      errorMessage: identical(errorMessage, _unset)
          ? this.errorMessage
          : errorMessage as String?,
    );
  }
}

class ParentConcernsController extends StateNotifier<ParentConcernsState> {
  ParentConcernsController(
    this._repo,
    this._attachmentRepo,
    this.studentId,
  ) : super(const ParentConcernsState()) {
    load();
  }

  final ParentTrustOpsRepository _repo;
  final AttachmentRepository _attachmentRepo;
  final String studentId;

  Future<void> setStatusFilter(ConcernStatus? status) async {
    state = state.copyWith(filterStatus: status);
    await load();
  }

  Future<void> load() async {
    state = state.copyWith(
      isLoading: true,
      isConsentBlocked: false,
      errorMessage: null,
    );
    try {
      final res = await _repo.fetchChildConcerns(
        studentId: studentId,
        status: state.filterStatus,
      );
      state = state.copyWith(isLoading: false, list: res, errorMessage: null);
    } on ApiError catch (err) {
      if (err.code == 'CONSENT_REQUIRED') {
        state = state.copyWith(
          isLoading: false,
          isConsentBlocked: true,
          list: null,
          errorMessage: null,
        );
        return;
      }
      state = state.copyWith(
        isLoading: false,
        errorMessage: formatFriendlyApiError(err),
      );
    } catch (_) {
      state = state.copyWith(
        isLoading: false,
        errorMessage: 'Unable to load concerns right now.',
      );
    }
  }

  Future<ConcernDetailResponse?> openDetail(String concernId) async {
    state = state.copyWith(isLoadingDetail: true, errorMessage: null);
    try {
      final detail = await _repo.fetchConcernDetail(concernId: concernId);
      state = state.copyWith(isLoadingDetail: false, selectedDetail: detail);
      return detail;
    } on ApiError catch (err) {
      state = state.copyWith(
        isLoadingDetail: false,
        errorMessage: formatFriendlyApiError(err),
      );
      return null;
    } catch (_) {
      state = state.copyWith(
        isLoadingDetail: false,
        errorMessage: 'Unable to load concern details.',
      );
      return null;
    }
  }

  Future<bool> submitConcern({
    required ConcernCategory category,
    required String subject,
    required String messageText,
    PickedAttachmentBytes? attachment,
  }) async {
    state = state.copyWith(isSubmitting: true, errorMessage: null);
    try {
      String? attachmentKey;
      if (attachment != null) {
        final uploaded = await _attachmentRepo.uploadAttachment(attachment);
        attachmentKey = uploaded.storageKey;
      }
      final created = await _repo.createChildConcern(
        studentId: studentId,
        category: category,
        subject: subject,
        messageText: messageText,
        attachmentKey: attachmentKey,
      );
      state = state.copyWith(isSubmitting: false, selectedDetail: created);
      await load();
      return true;
    } on ApiError catch (err) {
      state = state.copyWith(
        isSubmitting: false,
        errorMessage: formatFriendlyApiError(err),
      );
      return false;
    } catch (_) {
      state = state.copyWith(
        isSubmitting: false,
        errorMessage: 'Could not submit your concern. Please try again.',
      );
      return false;
    }
  }
}

final parentConcernsControllerProvider = StateNotifierProvider.autoDispose
    .family<ParentConcernsController, ParentConcernsState, String>(
  (ref, studentId) => ParentConcernsController(
    ref.watch(parentTrustOpsRepositoryProvider),
    ref.watch(attachmentRepositoryProvider),
    studentId,
  ),
);

class ParentTrustDashboardState {
  const ParentTrustDashboardState({
    this.isLoading = false,
    this.isConsentBlocked = false,
    this.scorecard,
    this.errorMessage,
  });

  final bool isLoading;
  final bool isConsentBlocked;
  final TrustDashboardScorecard? scorecard;
  final String? errorMessage;

  ParentTrustDashboardState copyWith({
    bool? isLoading,
    bool? isConsentBlocked,
    Object? scorecard = _unset,
    Object? errorMessage = _unset,
  }) {
    return ParentTrustDashboardState(
      isLoading: isLoading ?? this.isLoading,
      isConsentBlocked: isConsentBlocked ?? this.isConsentBlocked,
      scorecard: identical(scorecard, _unset)
          ? this.scorecard
          : scorecard as TrustDashboardScorecard?,
      errorMessage: identical(errorMessage, _unset)
          ? this.errorMessage
          : errorMessage as String?,
    );
  }
}

class ParentTrustDashboardController
    extends StateNotifier<ParentTrustDashboardState> {
  ParentTrustDashboardController(this._repo, this.studentId)
      : super(const ParentTrustDashboardState()) {
    load();
  }

  final ParentTrustOpsRepository _repo;
  final String studentId;

  Future<void> load() async {
    state = state.copyWith(
      isLoading: true,
      isConsentBlocked: false,
      errorMessage: null,
    );
    try {
      final scorecard = await _repo.fetchTrustDashboard(studentId: studentId);
      state = state.copyWith(
        isLoading: false,
        scorecard: scorecard,
        errorMessage: null,
      );
    } on ApiError catch (err) {
      if (err.code == 'CONSENT_REQUIRED') {
        state = state.copyWith(
          isLoading: false,
          isConsentBlocked: true,
          scorecard: null,
          errorMessage: null,
        );
        return;
      }
      state = state.copyWith(
        isLoading: false,
        errorMessage: formatFriendlyApiError(err),
      );
    } catch (_) {
      state = state.copyWith(
        isLoading: false,
        errorMessage: 'Unable to load Trust SLA scorecard right now.',
      );
    }
  }
}

final parentTrustDashboardControllerProvider = StateNotifierProvider.autoDispose
    .family<ParentTrustDashboardController, ParentTrustDashboardState, String>(
  (ref, studentId) => ParentTrustDashboardController(
    ref.watch(parentTrustOpsRepositoryProvider),
    studentId,
  ),
);
