import 'dart:typed_data';

import 'package:flutter/material.dart';

import 'local_media_store.dart';

class LocalMediaImage extends StatelessWidget {
  const LocalMediaImage({
    super.key,
    required this.reference,
    this.fit = BoxFit.cover,
    this.placeholder,
    this.cacheWidth,
    this.cacheHeight,
    this.filterQuality = FilterQuality.medium,
  });

  final String reference;
  final BoxFit fit;
  final Widget? placeholder;
  final int? cacheWidth;
  final int? cacheHeight;
  final FilterQuality filterQuality;

  @override
  Widget build(BuildContext context) {
    return FutureBuilder<Uint8List?>(
      future: localMediaStore.read(reference),
      builder: (context, snapshot) {
        final bytes = snapshot.data;
        if (bytes == null || bytes.isEmpty) {
          return placeholder ??
              const Center(child: CircularProgressIndicator());
        }
        return Image.memory(
          bytes,
          fit: fit,
          cacheWidth: cacheWidth,
          cacheHeight: cacheHeight,
          filterQuality: filterQuality,
          errorBuilder: (_, _, _) =>
              placeholder ?? const Icon(Icons.image_not_supported_outlined),
        );
      },
    );
  }
}
