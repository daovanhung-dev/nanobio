import 'dart:typed_data';

import 'local_media_store_stub.dart'
    if (dart.library.io) 'local_media_store_io.dart'
    if (dart.library.js_interop) 'local_media_store_web.dart'
    as platform;

abstract interface class LocalMediaStore {
  Future<String> save({
    required String directory,
    required String filename,
    required Uint8List bytes,
    bool relativeReference = false,
  });

  Future<Uint8List?> read(String reference);

  Future<void> write(String reference, Uint8List bytes);

  Future<bool> exists(String reference);

  Future<void> delete(String reference);
}

LocalMediaStore createLocalMediaStore() => platform.createLocalMediaStore();

final LocalMediaStore localMediaStore = createLocalMediaStore();
