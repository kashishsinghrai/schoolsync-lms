// Shared validated binary attachment upload/download service for homework and doubt screens.

import 'dart:typed_data';

import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/network/api_error.dart';
import '../../features/auth/application/auth_controller.dart';

/// Descriptor serialized on homework assignments, submissions, and doubt messages.
class AttachmentDescriptor {
  const AttachmentDescriptor({
    required this.storageKey,
    required this.mimeType,
    required this.filename,
    required this.downloadPath,
  });

  final String storageKey;
  final String mimeType;
  final String filename;
  final String downloadPath;

  factory AttachmentDescriptor.fromJson(Map<String, dynamic> json) {
    return AttachmentDescriptor(
      storageKey: json['storage_key'] as String,
      mimeType: json['mime_type'] as String,
      filename: json['filename'] as String,
      downloadPath: json['download_path'] as String,
    );
  }
}

/// Client-side selected file bytes awaiting upload validation (`<= 5 MB`, JPEG/PNG/PDF).
class PickedAttachmentBytes {
  const PickedAttachmentBytes({
    required this.filename,
    required this.mimeType,
    required this.bytes,
  });

  final String filename;
  final String mimeType;
  final Uint8List bytes;
}

/// Metadata returned by `POST /api/v1/attachments`.
class AttachmentUploadResult {
  const AttachmentUploadResult({
    required this.storageKey,
    required this.mimeType,
    required this.sizeBytes,
    required this.originalFilename,
    required this.downloadPath,
  });

  final String storageKey;
  final String mimeType;
  final int sizeBytes;
  final String originalFilename;
  final String downloadPath;

  AttachmentDescriptor toDescriptor() => AttachmentDescriptor(
        storageKey: storageKey,
        mimeType: mimeType,
        filename: originalFilename,
        downloadPath: downloadPath,
      );

  factory AttachmentUploadResult.fromJson(Map<String, dynamic> json) {
    return AttachmentUploadResult(
      storageKey: json['storage_key'] as String,
      mimeType: json['mime_type'] as String,
      sizeBytes: (json['size_bytes'] as num).toInt(),
      originalFilename: json['original_filename'] as String,
      downloadPath: json['download_path'] as String,
    );
  }
}

/// Contract for uploading binary attachments and downloading authorized attachment bytes.
abstract interface class AttachmentRepository {
  Future<AttachmentUploadResult> uploadAttachment(PickedAttachmentBytes picked);
}

class DioAttachmentRepository implements AttachmentRepository {
  const DioAttachmentRepository(this._dio);

  final Dio _dio;

  @override
  Future<AttachmentUploadResult> uploadAttachment(PickedAttachmentBytes picked) async {
    try {
      final formData = FormData.fromMap({
        'file': MultipartFile.fromBytes(
          picked.bytes,
          filename: picked.filename,
          contentType: DioMediaType.parse(picked.mimeType),
        ),
      });
      final res = await _dio.post<Map<String, dynamic>>(
        '/api/v1/attachments',
        data: formData,
        options: Options(extra: const {'requiresAuth': true}),
      );
      return AttachmentUploadResult.fromJson(res.data!);
    } on DioException catch (err) {
      throw ApiError.fromDioException(err);
    }
  }
}

final attachmentRepositoryProvider = Provider<AttachmentRepository>((ref) {
  final bundle = ref.watch(apiClientBundleProvider);
  return DioAttachmentRepository(bundle.dio);
});

/// Overridable picker delegate so platform file/camera pickers swap cleanly in UI and tests.
final attachmentPickerProvider =
    Provider<Future<PickedAttachmentBytes?> Function()?>((ref) => null);
