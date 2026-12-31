// Strongly-typed domain models for Parent Fees, Receipts, Concerns, and Trust SLA metrics.

import 'package:intl/intl.dart';

/// Formats integer paise cleanly into Indian Rupee currency text.
String formatPaiseInr(int paise) {
  final rupees = paise / 100.0;
  final decimals = paise % 100 == 0 ? 0 : 2;
  return NumberFormat.currency(
    locale: 'en_IN',
    symbol: '₹',
    decimalDigits: decimals,
  ).format(rupees);
}

enum FeeCategory {
  tuition('TUITION'),
  lab('LAB'),
  bus('BUS'),
  exam('EXAM'),
  other('OTHER');

  const FeeCategory(this.apiValue);
  final String apiValue;

  static FeeCategory fromApi(String? raw) {
    for (final value in values) {
      if (value.apiValue == raw) {
        return value;
      }
    }
    return FeeCategory.other;
  }
}

enum InvoiceStatus {
  pending('PENDING'),
  dueSoon('DUE_SOON'),
  partial('PARTIAL'),
  paid('PAID'),
  overdue('OVERDUE'),
  waived('WAIVED');

  const InvoiceStatus(this.apiValue);
  final String apiValue;

  static InvoiceStatus fromApi(String? raw) {
    for (final value in values) {
      if (value.apiValue == raw) {
        return value;
      }
    }
    return InvoiceStatus.pending;
  }
}

enum PaymentMode {
  cash('CASH'),
  upi('UPI'),
  card('CARD'),
  bankTransfer('BANK_TRANSFER');

  const PaymentMode(this.apiValue);
  final String apiValue;

  static PaymentMode fromApi(String? raw) {
    for (final value in values) {
      if (value.apiValue == raw) {
        return value;
      }
    }
    return PaymentMode.cash;
  }
}

enum ConcernCategory {
  bus('BUS'),
  studies('STUDIES'),
  fees('FEES'),
  other('OTHER');

  const ConcernCategory(this.apiValue);
  final String apiValue;

  static ConcernCategory fromApi(String? raw) {
    for (final value in values) {
      if (value.apiValue == raw) {
        return value;
      }
    }
    return ConcernCategory.other;
  }
}

enum ConcernStatus {
  open('OPEN'),
  inProgress('IN_PROGRESS'),
  resolved('RESOLVED');

  const ConcernStatus(this.apiValue);
  final String apiValue;

  static ConcernStatus fromApi(String? raw) {
    for (final value in values) {
      if (value.apiValue == raw) {
        return value;
      }
    }
    return ConcernStatus.open;
  }
}

enum TrustSlaStatusTag {
  met('MET'),
  delayed('DELAYED'),
  noData('NO_DATA');

  const TrustSlaStatusTag(this.apiValue);
  final String apiValue;

  static TrustSlaStatusTag fromApi(String? raw) {
    for (final value in values) {
      if (value.apiValue == raw) {
        return value;
      }
    }
    return TrustSlaStatusTag.noData;
  }
}

class FeePaymentReceiptItem {
  const FeePaymentReceiptItem({
    required this.id,
    required this.invoiceId,
    required this.studentId,
    required this.amountPaise,
    required this.paymentMode,
    required this.receiptNumber,
    required this.recordedByName,
    required this.paidAt,
    required this.createdAt,
    this.externalReference,
    this.notes,
  });

  final String id;
  final String invoiceId;
  final String studentId;
  final int amountPaise;
  final PaymentMode paymentMode;
  final String receiptNumber;
  final String? externalReference;
  final String? notes;
  final String recordedByName;
  final DateTime paidAt;
  final DateTime createdAt;

  factory FeePaymentReceiptItem.fromJson(Map<String, dynamic> json) {
    return FeePaymentReceiptItem(
      id: json['id'] as String,
      invoiceId: json['invoice_id'] as String,
      studentId: json['student_id'] as String,
      amountPaise: (json['amount_paise'] as num).toInt(),
      paymentMode: PaymentMode.fromApi(json['payment_mode'] as String?),
      receiptNumber: json['receipt_number'] as String,
      externalReference: json['external_reference'] as String?,
      notes: json['notes'] as String?,
      recordedByName: json['recorded_by_name'] as String,
      paidAt: DateTime.parse(json['paid_at'] as String),
      createdAt: DateTime.parse(json['created_at'] as String),
    );
  }
}

class FeePaymentReceiptDetail {
  const FeePaymentReceiptDetail({
    required this.id,
    required this.receiptNumber,
    required this.schoolName,
    required this.schoolCode,
    required this.invoiceId,
    required this.invoiceTitle,
    required this.category,
    required this.studentId,
    required this.studentName,
    required this.amountPaise,
    required this.invoiceTotalPaise,
    required this.invoicePaidPaise,
    required this.balancePaise,
    required this.paymentMode,
    required this.recordedByName,
    required this.paidAt,
    this.admissionNumber,
    this.className,
    this.sectionName,
    this.externalReference,
    this.notes,
  });

  final String id;
  final String receiptNumber;
  final String schoolName;
  final String schoolCode;
  final String invoiceId;
  final String invoiceTitle;
  final FeeCategory category;
  final String studentId;
  final String studentName;
  final String? admissionNumber;
  final String? className;
  final String? sectionName;
  final int amountPaise;
  final int invoiceTotalPaise;
  final int invoicePaidPaise;
  final int balancePaise;
  final PaymentMode paymentMode;
  final String? externalReference;
  final String? notes;
  final String recordedByName;
  final DateTime paidAt;

  factory FeePaymentReceiptDetail.fromJson(Map<String, dynamic> json) {
    return FeePaymentReceiptDetail(
      id: json['id'] as String,
      receiptNumber: json['receipt_number'] as String,
      schoolName: json['school_name'] as String,
      schoolCode: json['school_code'] as String,
      invoiceId: json['invoice_id'] as String,
      invoiceTitle: json['invoice_title'] as String,
      category: FeeCategory.fromApi(json['category'] as String?),
      studentId: json['student_id'] as String,
      studentName: json['student_name'] as String,
      admissionNumber: json['admission_number'] as String?,
      className: json['class_name'] as String?,
      sectionName: json['section_name'] as String?,
      amountPaise: (json['amount_paise'] as num).toInt(),
      invoiceTotalPaise: (json['invoice_total_paise'] as num).toInt(),
      invoicePaidPaise: (json['invoice_paid_paise'] as num).toInt(),
      balancePaise: (json['balance_paise'] as num).toInt(),
      paymentMode: PaymentMode.fromApi(json['payment_mode'] as String?),
      externalReference: json['external_reference'] as String?,
      notes: json['notes'] as String?,
      recordedByName: json['recorded_by_name'] as String,
      paidAt: DateTime.parse(json['paid_at'] as String),
    );
  }
}

class ParentFeeInvoiceItem {
  const ParentFeeInvoiceItem({
    required this.id,
    required this.title,
    required this.category,
    required this.amountPaise,
    required this.paidPaise,
    required this.balancePaise,
    required this.dueDate,
    required this.status,
    required this.payments,
    this.lastRemindedAt,
  });

  final String id;
  final String title;
  final FeeCategory category;
  final int amountPaise;
  final int paidPaise;
  final int balancePaise;
  final DateTime dueDate;
  final InvoiceStatus status;
  final DateTime? lastRemindedAt;
  final List<FeePaymentReceiptItem> payments;

  factory ParentFeeInvoiceItem.fromJson(Map<String, dynamic> json) {
    final rawPayments = (json['payments'] as List<dynamic>?) ?? const [];
    return ParentFeeInvoiceItem(
      id: json['id'] as String,
      title: json['title'] as String,
      category: FeeCategory.fromApi(json['category'] as String?),
      amountPaise: (json['amount_paise'] as num).toInt(),
      paidPaise: (json['paid_paise'] as num).toInt(),
      balancePaise: (json['balance_paise'] as num).toInt(),
      dueDate: DateTime.parse(json['due_date'] as String),
      status: InvoiceStatus.fromApi(json['status'] as String?),
      lastRemindedAt: json['last_reminded_at'] != null
          ? DateTime.parse(json['last_reminded_at'] as String)
          : null,
      payments: rawPayments
          .whereType<Map<String, dynamic>>()
          .map(FeePaymentReceiptItem.fromJson)
          .toList(),
    );
  }
}

class ParentChildFeesSummary {
  const ParentChildFeesSummary({
    required this.studentId,
    required this.fullName,
    required this.totalDuePaise,
    required this.totalPaidPaise,
    required this.paymentInstructions,
    required this.invoices,
    this.className,
    this.sectionName,
  });

  final String studentId;
  final String fullName;
  final String? className;
  final String? sectionName;
  final int totalDuePaise;
  final int totalPaidPaise;
  final String paymentInstructions;
  final List<ParentFeeInvoiceItem> invoices;

  factory ParentChildFeesSummary.fromJson(Map<String, dynamic> json) {
    final rawInvoices = (json['invoices'] as List<dynamic>?) ?? const [];
    return ParentChildFeesSummary(
      studentId: json['student_id'] as String,
      fullName: json['full_name'] as String,
      className: json['class_name'] as String?,
      sectionName: json['section_name'] as String?,
      totalDuePaise: (json['total_due_paise'] as num).toInt(),
      totalPaidPaise: (json['total_paid_paise'] as num).toInt(),
      paymentInstructions: json['payment_instructions'] as String,
      invoices: rawInvoices
          .whereType<Map<String, dynamic>>()
          .map(ParentFeeInvoiceItem.fromJson)
          .toList(),
    );
  }
}

class ConcernTimelineEntry {
  const ConcernTimelineEntry({
    required this.id,
    required this.actorName,
    required this.actorRole,
    required this.statusSnapshot,
    required this.noteText,
    required this.createdAt,
    this.attachmentDownloadPath,
  });

  final String id;
  final String actorName;
  final String actorRole;
  final ConcernStatus statusSnapshot;
  final String noteText;
  final String? attachmentDownloadPath;
  final DateTime createdAt;

  factory ConcernTimelineEntry.fromJson(Map<String, dynamic> json) {
    return ConcernTimelineEntry(
      id: json['id'] as String,
      actorName: json['actor_name'] as String,
      actorRole: json['actor_role'] as String,
      statusSnapshot: ConcernStatus.fromApi(json['status_snapshot'] as String?),
      noteText: json['note_text'] as String,
      attachmentDownloadPath: json['attachment_download_path'] as String?,
      createdAt: DateTime.parse(json['created_at'] as String),
    );
  }
}

class ConcernSummaryItem {
  const ConcernSummaryItem({
    required this.id,
    required this.ticketCode,
    required this.studentId,
    required this.studentName,
    required this.parentName,
    required this.category,
    required this.subject,
    required this.status,
    required this.slaDueAt,
    required this.slaBreached,
    required this.version,
    required this.createdAt,
    required this.updatedAt,
    this.assignedToUserId,
    this.assignedToName,
    this.firstRespondedAt,
    this.resolvedAt,
  });

  final String id;
  final String ticketCode;
  final String studentId;
  final String studentName;
  final String parentName;
  final ConcernCategory category;
  final String subject;
  final ConcernStatus status;
  final String? assignedToUserId;
  final String? assignedToName;
  final DateTime slaDueAt;
  final bool slaBreached;
  final DateTime? firstRespondedAt;
  final DateTime? resolvedAt;
  final int version;
  final DateTime createdAt;
  final DateTime updatedAt;

  factory ConcernSummaryItem.fromJson(Map<String, dynamic> json) {
    return ConcernSummaryItem(
      id: json['id'] as String,
      ticketCode: json['ticket_code'] as String,
      studentId: json['student_id'] as String,
      studentName: json['student_name'] as String,
      parentName: json['parent_name'] as String,
      category: ConcernCategory.fromApi(json['category'] as String?),
      subject: json['subject'] as String,
      status: ConcernStatus.fromApi(json['status'] as String?),
      assignedToUserId: json['assigned_to_user_id'] as String?,
      assignedToName: json['assigned_to_name'] as String?,
      slaDueAt: DateTime.parse(json['sla_due_at'] as String),
      slaBreached: (json['sla_breached'] as bool?) ?? false,
      firstRespondedAt: json['first_responded_at'] != null
          ? DateTime.parse(json['first_responded_at'] as String)
          : null,
      resolvedAt: json['resolved_at'] != null
          ? DateTime.parse(json['resolved_at'] as String)
          : null,
      version: (json['version'] as num).toInt(),
      createdAt: DateTime.parse(json['created_at'] as String),
      updatedAt: DateTime.parse(json['updated_at'] as String),
    );
  }
}

class ConcernDetailResponse {
  const ConcernDetailResponse({
    required this.id,
    required this.ticketCode,
    required this.studentId,
    required this.studentName,
    required this.parentName,
    required this.category,
    required this.subject,
    required this.messageText,
    required this.status,
    required this.slaDueAt,
    required this.slaBreached,
    required this.version,
    required this.createdAt,
    required this.updatedAt,
    required this.updates,
    this.attachmentDownloadPath,
    this.assignedToUserId,
    this.assignedToName,
    this.firstRespondedAt,
    this.resolvedAt,
    this.resolutionSummary,
  });

  final String id;
  final String ticketCode;
  final String studentId;
  final String studentName;
  final String parentName;
  final ConcernCategory category;
  final String subject;
  final String messageText;
  final String? attachmentDownloadPath;
  final ConcernStatus status;
  final String? assignedToUserId;
  final String? assignedToName;
  final DateTime slaDueAt;
  final bool slaBreached;
  final DateTime? firstRespondedAt;
  final DateTime? resolvedAt;
  final String? resolutionSummary;
  final int version;
  final DateTime createdAt;
  final DateTime updatedAt;
  final List<ConcernTimelineEntry> updates;

  factory ConcernDetailResponse.fromJson(Map<String, dynamic> json) {
    final rawUpdates = (json['updates'] as List<dynamic>?) ?? const [];
    return ConcernDetailResponse(
      id: json['id'] as String,
      ticketCode: json['ticket_code'] as String,
      studentId: json['student_id'] as String,
      studentName: json['student_name'] as String,
      parentName: json['parent_name'] as String,
      category: ConcernCategory.fromApi(json['category'] as String?),
      subject: json['subject'] as String,
      messageText: json['message_text'] as String,
      attachmentDownloadPath: json['attachment_download_path'] as String?,
      status: ConcernStatus.fromApi(json['status'] as String?),
      assignedToUserId: json['assigned_to_user_id'] as String?,
      assignedToName: json['assigned_to_name'] as String?,
      slaDueAt: DateTime.parse(json['sla_due_at'] as String),
      slaBreached: (json['sla_breached'] as bool?) ?? false,
      firstRespondedAt: json['first_responded_at'] != null
          ? DateTime.parse(json['first_responded_at'] as String)
          : null,
      resolvedAt: json['resolved_at'] != null
          ? DateTime.parse(json['resolved_at'] as String)
          : null,
      resolutionSummary: json['resolution_summary'] as String?,
      version: (json['version'] as num).toInt(),
      createdAt: DateTime.parse(json['created_at'] as String),
      updatedAt: DateTime.parse(json['updated_at'] as String),
      updates: rawUpdates
          .whereType<Map<String, dynamic>>()
          .map(ConcernTimelineEntry.fromJson)
          .toList(),
    );
  }
}

class ConcernListResponse {
  const ConcernListResponse({
    required this.openCount,
    required this.inProgressCount,
    required this.resolvedCount,
    required this.overdueSlaCount,
    required this.items,
    required this.total,
  });

  final int openCount;
  final int inProgressCount;
  final int resolvedCount;
  final int overdueSlaCount;
  final List<ConcernSummaryItem> items;
  final int total;

  factory ConcernListResponse.fromJson(Map<String, dynamic> json) {
    final rawItems = (json['items'] as List<dynamic>?) ?? const [];
    return ConcernListResponse(
      openCount: (json['open_count'] as num).toInt(),
      inProgressCount: (json['in_progress_count'] as num).toInt(),
      resolvedCount: (json['resolved_count'] as num).toInt(),
      overdueSlaCount: (json['overdue_sla_count'] as num).toInt(),
      items: rawItems
          .whereType<Map<String, dynamic>>()
          .map(ConcernSummaryItem.fromJson)
          .toList(),
      total: (json['total'] as num).toInt(),
    );
  }
}

class TrustSlaMetricEvaluation {
  const TrustSlaMetricEvaluation({
    required this.metricKey,
    required this.displayTitle,
    required this.targetLabel,
    required this.actualLabel,
    required this.sampleCount,
    required this.met,
    required this.statusTag,
    this.compliancePercent,
  });

  final String metricKey;
  final String displayTitle;
  final String targetLabel;
  final String actualLabel;
  final int? compliancePercent;
  final int sampleCount;
  final bool met;
  final TrustSlaStatusTag statusTag;

  factory TrustSlaMetricEvaluation.fromJson(Map<String, dynamic> json) {
    return TrustSlaMetricEvaluation(
      metricKey: json['metric_key'] as String,
      displayTitle: json['display_title'] as String,
      targetLabel: json['target_label'] as String,
      actualLabel: json['actual_label'] as String,
      compliancePercent: (json['compliance_percent'] as num?)?.toInt(),
      sampleCount: (json['sample_count'] as num).toInt(),
      met: (json['met'] as bool?) ?? false,
      statusTag: TrustSlaStatusTag.fromApi(json['status_tag'] as String?),
    );
  }
}

class TrustDashboardScorecard {
  const TrustDashboardScorecard({
    required this.academicYearName,
    required this.metCount,
    required this.evaluatedCount,
    required this.metrics,
    this.studentId,
    this.fullName,
    this.summaryLabel,
  });

  final String? studentId;
  final String? fullName;
  final String academicYearName;
  final int metCount;
  final int evaluatedCount;
  final String? summaryLabel;
  final List<TrustSlaMetricEvaluation> metrics;

  factory TrustDashboardScorecard.fromJson(Map<String, dynamic> json) {
    final rawMetrics = (json['metrics'] as List<dynamic>?) ?? const [];
    return TrustDashboardScorecard(
      studentId: json['student_id'] as String?,
      fullName: json['full_name'] as String?,
      academicYearName: json['academic_year_name'] as String,
      metCount: (json['met_count'] as num).toInt(),
      evaluatedCount: (json['evaluated_count'] as num).toInt(),
      summaryLabel: json['summary_label'] as String?,
      metrics: rawMetrics
          .whereType<Map<String, dynamic>>()
          .map(TrustSlaMetricEvaluation.fromJson)
          .toList(),
    );
  }
}
