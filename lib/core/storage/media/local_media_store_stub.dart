import 'dart:typed_data';

import 'local_media_store.dart';

LocalMediaStore createLocalMediaStore() => _UnsupportedLocalMediaStore();

class _UnsupportedLocalMediaStore implements LocalMediaStore {
  @override
  Future<void> delete(String reference) async {}

  @override
  Future<bool> exists(String reference) async => false;

  @override
  Future<Uint8List?> read(String reference) async => null;

  @override
  Future<void> write(String reference, Uint8List bytes) async {
    throw UnsupportedError('Local media storage is unavailable.');
  }

  @override
  Future<String> save({
    required String directory,
    required String filename,
    required Uint8List bytes,
    bool relativeReference = false,
  }) => Future.error(UnsupportedError('Local media storage is unavailable.'));
}
