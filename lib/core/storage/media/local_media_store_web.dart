import 'dart:async';
import 'dart:js_interop';
import 'dart:math';
import 'dart:typed_data';

import 'package:web/web.dart' as web;

import 'local_media_store.dart';

const _databaseName = 'nanobio-local-media';
const _databaseVersion = 1;
const _storeName = 'images';
const _referencePrefix = 'idb:';

LocalMediaStore createLocalMediaStore() => _IndexedDbLocalMediaStore();

class _IndexedDbLocalMediaStore implements LocalMediaStore {
  Future<web.IDBDatabase>? _opening;

  @override
  Future<String> save({
    required String directory,
    required String filename,
    required Uint8List bytes,
    bool relativeReference = false,
  }) async {
    final id =
        '${DateTime.now().microsecondsSinceEpoch.toRadixString(36)}-'
        '${Random.secure().nextInt(0x7fffffff).toRadixString(36)}';
    final reference = '$_referencePrefix$id';
    final database = await _database();
    final transaction = database.transaction(_storeName.toJS, 'readwrite');
    final committed = _transactionCommitted(transaction);
    try {
      await _request(
        transaction.objectStore(_storeName).put(bytes.toJS, id.toJS),
      );
      await committed;
    } catch (_) {
      await committed.catchError((_) {});
      rethrow;
    }
    return reference;
  }

  @override
  Future<Uint8List?> read(String reference) async {
    final id = _idFromReference(reference);
    if (id == null) return null;
    final database = await _database();
    final transaction = database.transaction(_storeName.toJS, 'readonly');
    final request = transaction.objectStore(_storeName).get(id.toJS);
    final result = await _request(request);
    if (result == null) return null;
    return Uint8List.fromList((result as JSUint8Array).toDart);
  }

  @override
  Future<void> write(String reference, Uint8List bytes) async {
    final id = _idFromReference(reference);
    if (id == null) {
      throw ArgumentError.value(reference, 'reference', 'Invalid media key.');
    }
    final database = await _database();
    final transaction = database.transaction(_storeName.toJS, 'readwrite');
    final committed = _transactionCommitted(transaction);
    try {
      await _request(
        transaction.objectStore(_storeName).put(bytes.toJS, id.toJS),
      );
      await committed;
    } catch (_) {
      await committed.catchError((_) {});
      rethrow;
    }
  }

  @override
  Future<bool> exists(String reference) async => await read(reference) != null;

  @override
  Future<void> delete(String reference) async {
    final id = _idFromReference(reference);
    if (id == null) return;
    final database = await _database();
    final transaction = database.transaction(_storeName.toJS, 'readwrite');
    final committed = _transactionCommitted(transaction);
    try {
      await _request(transaction.objectStore(_storeName).delete(id.toJS));
      await committed;
    } catch (_) {
      await committed.catchError((_) {});
      rethrow;
    }
  }

  String? _idFromReference(String reference) {
    final value = reference.trim();
    if (!value.startsWith(_referencePrefix)) return null;
    final id = value.substring(_referencePrefix.length);
    return id.isEmpty ? null : id;
  }

  Future<web.IDBDatabase> _database() {
    return _opening ??= _openDatabase();
  }

  Future<web.IDBDatabase> _openDatabase() async {
    final request = web.window.indexedDB.open(_databaseName, _databaseVersion);
    request.onupgradeneeded = ((web.Event _) {
      final database = request.result as web.IDBDatabase;
      database.createObjectStore(_storeName);
    }).toJS;
    final completer = Completer<web.IDBDatabase>();
    request.onsuccess = ((web.Event _) {
      completer.complete(request.result as web.IDBDatabase);
    }).toJS;
    request.onerror = ((web.Event _) {
      completer.completeError(
        StateError(request.error?.message ?? 'Could not open media storage.'),
      );
    }).toJS;
    try {
      return await completer.future;
    } catch (_) {
      _opening = null;
      rethrow;
    }
  }

  Future<JSAny?> _request(web.IDBRequest request) {
    final completer = Completer<JSAny?>();
    request.onsuccess = ((web.Event _) => completer.complete(
      request.result,
    )).toJS;
    request.onerror = ((web.Event _) {
      completer.completeError(
        StateError(request.error?.message ?? 'Media storage request failed.'),
      );
    }).toJS;
    return completer.future;
  }

  Future<void> _transactionCommitted(web.IDBTransaction transaction) {
    final completer = Completer<void>();
    transaction.oncomplete = ((web.Event _) {
      if (!completer.isCompleted) completer.complete();
    }).toJS;
    transaction.onabort = ((web.Event _) {
      if (!completer.isCompleted) {
        completer.completeError(
          StateError(
            transaction.error?.message ?? 'Media storage was aborted.',
          ),
        );
      }
    }).toJS;
    transaction.onerror = ((web.Event _) {
      if (!completer.isCompleted) {
        completer.completeError(
          StateError(transaction.error?.message ?? 'Media storage failed.'),
        );
      }
    }).toJS;
    return completer.future;
  }
}
