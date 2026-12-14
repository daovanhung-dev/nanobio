import 'dart:typed_data';

import 'package:image/image.dart' as image_codec;
import 'package:image_picker/image_picker.dart';
import 'package:nano_app/core/storage/media/local_media_store.dart';
import 'package:nano_app/services/image_picker/image_picker_service.dart';

enum ScheduleProofErrorCode { invalidImage, imageTooLarge, cannotSave }

class ScheduleProofException implements Exception {
  final ScheduleProofErrorCode code;
  final String message;

  const ScheduleProofException(this.code, this.message);

  @override
  String toString() => message;
}

class ScheduleProofImageService {
  static const proofDirectoryName = 'schedule_proofs';
  static const _maxDimension = 1920;

  final ImagePickerService imagePickerService;
  final LocalMediaStore mediaStore;
  final DateTime Function() _now;

  ScheduleProofImageService({
    required this.imagePickerService,
    LocalMediaStore? mediaStore,
    DateTime Function()? now,
  }) : mediaStore = mediaStore ?? localMediaStore,
       _now = now ?? DateTime.now;

  Future<String?> captureProofForItem(String itemId) async {
    final image = await imagePickerService
        .pickFromCameraWithPermissionFeedback();
    if (image == null) return null;

    final validationError = await imagePickerService.getValidationError(image);
    if (validationError != null) {
      throw ScheduleProofException(
        ScheduleProofErrorCode.invalidImage,
        validationError,
      );
    }
    return normalizeAndSaveProof(image, itemId: itemId);
  }

  /// Giải mã và mã hóa lại JPEG để áp dụng hướng xoay, giới hạn kích thước và
  /// loại metadata (bao gồm vị trí) trước khi ảnh được lưu hoặc tải lên cloud.
  Future<String> normalizeAndSaveProof(
    XFile source, {
    required String itemId,
  }) async {
    try {
      final decoded = image_codec.decodeImage(await source.readAsBytes());
      if (decoded == null) {
        throw const ScheduleProofException(
          ScheduleProofErrorCode.invalidImage,
          'Ảnh minh chứng không hợp lệ. Bạn chụp lại ảnh khác nhé.',
        );
      }

      var normalized = image_codec.bakeOrientation(decoded);
      if (normalized.width > _maxDimension ||
          normalized.height > _maxDimension) {
        normalized = normalized.width >= normalized.height
            ? image_codec.copyResize(normalized, width: _maxDimension)
            : image_codec.copyResize(normalized, height: _maxDimension);
      }

      // bakeOrientation/copyResize giữ lại EXIF từ ảnh nguồn. Xóa rõ ràng để
      // tọa độ GPS, thông tin thiết bị và các metadata riêng tư không được
      // ghi vào JPEG minh chứng.
      normalized.exif.clear();
      final jpegBytes = image_codec.encodeJpg(normalized, quality: 85);
      if (jpegBytes.length > ImagePickerService.maxFileSizeBytes) {
        throw const ScheduleProofException(
          ScheduleProofErrorCode.imageTooLarge,
          'Ảnh minh chứng vượt quá 5 MB. Bạn chụp lại ảnh gọn hơn nhé.',
        );
      }

      final timestamp = _now().toUtc().microsecondsSinceEpoch;
      final filename = 'schedule_${_safeFilenamePart(itemId)}_$timestamp.jpg';
      final reference = await mediaStore.save(
        directory: proofDirectoryName,
        filename: filename,
        bytes: Uint8List.fromList(jpegBytes),
        relativeReference: true,
      );
      return reference;
    } on ScheduleProofException {
      rethrow;
    } catch (_) {
      throw const ScheduleProofException(
        ScheduleProofErrorCode.cannotSave,
        'Nabi chưa thể lưu ảnh minh chứng lúc này. Mình thử lại sau nhé.',
      );
    }
  }

  Future<Uint8List?> readProofBytes(String storedPath) =>
      mediaStore.read(storedPath);

  Future<bool> proofExists(String storedPath) => mediaStore.exists(storedPath);

  Future<void> deleteProof(String storedPath) => mediaStore.delete(storedPath);

  Future<void> restoreProofFromCloud(
    String storedPath,
    Uint8List cloudBytes,
  ) async {
    final normalizedPath = storedPath.trim().replaceAll('\\', '/');
    final isIndexedDbReference = normalizedPath.startsWith('idb:');
    if ((!isIndexedDbReference &&
            !normalizedPath.startsWith('$proofDirectoryName/')) ||
        normalizedPath.contains('..') ||
        (!isIndexedDbReference &&
            !normalizedPath.toLowerCase().endsWith('.jpg'))) {
      throw const ScheduleProofException(
        ScheduleProofErrorCode.cannotSave,
        'Đường dẫn ảnh minh chứng chưa hợp lệ.',
      );
    }
    if (cloudBytes.isEmpty ||
        cloudBytes.length > ImagePickerService.maxFileSizeBytes) {
      throw const ScheduleProofException(
        ScheduleProofErrorCode.invalidImage,
        'Ảnh minh chứng trên đám mây chưa hợp lệ.',
      );
    }

    try {
      final decoded = image_codec.decodeImage(cloudBytes);
      if (decoded == null) {
        throw const ScheduleProofException(
          ScheduleProofErrorCode.invalidImage,
          'Ảnh minh chứng trên đám mây chưa hợp lệ.',
        );
      }
      var normalized = image_codec.bakeOrientation(decoded);
      normalized.exif.clear();
      if (normalized.width > _maxDimension ||
          normalized.height > _maxDimension) {
        normalized = normalized.width >= normalized.height
            ? image_codec.copyResize(normalized, width: _maxDimension)
            : image_codec.copyResize(normalized, height: _maxDimension);
      }
      final jpegBytes = image_codec.encodeJpg(normalized, quality: 85);
      if (jpegBytes.length > ImagePickerService.maxFileSizeBytes) {
        throw const ScheduleProofException(
          ScheduleProofErrorCode.imageTooLarge,
          'Ảnh minh chứng trên đám mây vượt quá 5 MB.',
        );
      }
      await mediaStore.write(normalizedPath, Uint8List.fromList(jpegBytes));
    } on ScheduleProofException {
      rethrow;
    } catch (_) {
      throw const ScheduleProofException(
        ScheduleProofErrorCode.cannotSave,
        'Nabi chưa thể tải lại ảnh minh chứng lúc này.',
      );
    }
  }

  String _safeFilenamePart(String value) {
    final safe = value
        .trim()
        .replaceAll(RegExp(r'[^A-Za-z0-9_-]+'), '_')
        .replaceAll(RegExp(r'_+'), '_');
    return safe.isEmpty ? 'item' : safe;
  }
}
