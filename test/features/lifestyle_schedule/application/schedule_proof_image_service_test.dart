import 'dart:io';
import 'dart:typed_data';

import 'package:flutter_test/flutter_test.dart';
import 'package:image/image.dart' as image_codec;
import 'package:image_picker/image_picker.dart';
import 'package:nano_app/app_versions/v1/features/lifestyle_schedule/application/schedule_proof_image_service.dart';
import 'package:nano_app/core/storage/media/local_media_store_io.dart';
import 'package:nano_app/services/image_picker/image_picker_service.dart';
import 'package:path/path.dart' as path;
import 'package:permission_handler/permission_handler.dart';

void main() {
  late Directory root;
  late Directory sourceDirectory;
  late ScheduleProofImageService service;

  setUp(() async {
    root = await Directory.systemTemp.createTemp('nanobio_proof_root_');
    sourceDirectory = await Directory.systemTemp.createTemp(
      'nanobio_proof_source_',
    );
    service = ScheduleProofImageService(
      imagePickerService: ImagePickerService(),
      mediaStore: FileSystemLocalMediaStore(rootDirectory: () async => root),
      now: () => DateTime.utc(2026, 7, 13, 1, 2, 3),
    );
  });

  tearDown(() async {
    await root.delete(recursive: true);
    await sourceDirectory.delete(recursive: true);
  });

  test('normalizes proof to private relative JPEG path', () async {
    final source = File(path.join(sourceDirectory.path, 'camera.png'));
    final rawImage = image_codec.Image(width: 2400, height: 1200);
    image_codec.fill(rawImage, color: image_codec.ColorRgb8(20, 160, 120));
    await source.writeAsBytes(image_codec.encodePng(rawImage));

    final storedPath = await service.normalizeAndSaveProof(
      XFile(source.path),
      itemId: 'task/unsafe',
    );
    final saved = await service.readProofBytes(storedPath);
    final decoded = image_codec.decodeJpg(saved!);

    expect(storedPath, startsWith('schedule_proofs/'));
    expect(storedPath, endsWith('.jpg'));
    expect(storedPath, isNot(contains('..')));
    expect(await service.proofExists(storedPath), isTrue);
    expect(decoded, isNotNull);
    expect(decoded!.width, 1920);
    expect(decoded.height, 960);
    expect(decoded.exif.isEmpty, isTrue);
    expect(saved.length, lessThanOrEqualTo(5 * 1024 * 1024));
  });

  test('camera permission denial is surfaced for schedule proof flow', () async {
    final proofService = ScheduleProofImageService(
      imagePickerService: ImagePickerService(
        cameraPermissionRequest: () async => PermissionStatus.denied,
      ),
      mediaStore: FileSystemLocalMediaStore(rootDirectory: () async => root),
    );

    await expectLater(
      proofService.captureProofForItem('schedule-1'),
      throwsA(
        isA<ImagePickerServiceException>()
            .having(
              (error) => error.kind,
              'kind',
              ImagePickerFailureKind.permission,
            )
            .having(
              (error) => error.userMessage,
              'message',
              contains('cho phép NanoBio sử dụng máy ảnh'),
            ),
      ),
    );
  });

  test('deleteProof only deletes app-relative proof', () async {
    final relative = 'schedule_proofs/delete-me.jpg';
    await service.mediaStore.write(
      relative,
      Uint8List.fromList('proof'.codeUnits),
    );

    await service.deleteProof(relative);

    expect(await service.proofExists(relative), isFalse);
  });
}
