import 'dart:io';
import 'dart:typed_data';

import 'package:path/path.dart' as path;
import 'package:path_provider/path_provider.dart';

import 'local_media_store.dart';

LocalMediaStore createLocalMediaStore() => FileSystemLocalMediaStore();

class FileSystemLocalMediaStore implements LocalMediaStore {
  FileSystemLocalMediaStore({Future<Directory> Function()? rootDirectory})
    : _rootDirectory = rootDirectory ?? getApplicationDocumentsDirectory;

  final Future<Directory> Function() _rootDirectory;

  Future<Directory> get _root => _rootDirectory();

  @override
  Future<String> save({
    required String directory,
    required String filename,
    required Uint8List bytes,
    bool relativeReference = false,
  }) async {
    final root = await _root;
    final safeDirectory = _safeSegments(directory);
    final targetDirectory = Directory(
      path.joinAll([root.path, ...safeDirectory]),
    );
    await targetDirectory.create(recursive: true);
    final target = File(
      path.join(targetDirectory.path, _safeFilename(filename)),
    );
    await target.writeAsBytes(bytes, flush: true);
    return relativeReference
        ? path.joinAll([...safeDirectory, _safeFilename(filename)])
        : target.path;
  }

  @override
  Future<Uint8List?> read(String reference) async {
    final file = await _resolve(reference);
    if (file == null || !await file.exists()) return null;
    return file.readAsBytes();
  }

  @override
  Future<void> write(String reference, Uint8List bytes) async {
    final file = await _resolve(reference);
    if (file == null) {
      throw ArgumentError.value(reference, 'reference', 'Invalid media path.');
    }
    await file.parent.create(recursive: true);
    await file.writeAsBytes(bytes, flush: true);
  }

  @override
  Future<bool> exists(String reference) async {
    final file = await _resolve(reference);
    return file != null && await file.exists();
  }

  @override
  Future<void> delete(String reference) async {
    final file = await _resolve(reference);
    if (file != null && await file.exists()) await file.delete();
  }

  Future<File?> _resolve(String reference) async {
    final normalized = reference.trim();
    if (normalized.isEmpty || normalized.startsWith('idb:')) return null;
    final root = await _root;
    final candidate = path.isAbsolute(normalized)
        ? path.normalize(normalized)
        : path.normalize(path.join(root.path, normalized));
    final rootPath = path.normalize(root.path);
    if (candidate != rootPath && !path.isWithin(rootPath, candidate)) {
      return null;
    }
    return File(candidate);
  }

  List<String> _safeSegments(String value) => value
      .replaceAll('\\', '/')
      .split('/')
      .where(
        (segment) => segment.isNotEmpty && segment != '.' && segment != '..',
      )
      .map((segment) => segment.replaceAll(RegExp(r'[^A-Za-z0-9_-]'), '_'))
      .toList(growable: false);

  String _safeFilename(String value) {
    final safe = path
        .basename(value)
        .replaceAll(RegExp(r'[^A-Za-z0-9._-]'), '_');
    return safe.isEmpty ? 'image.jpg' : safe;
  }
}
