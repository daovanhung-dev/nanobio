import 'package:flutter/services.dart';

typedef NabiEspSetupStatusReader = Future<Map<String, Object?>> Function();

/// Polls only the ESP's local status endpoint until its authenticated voice
/// channel is open. Temporary loss of the local AP during AP+STA channel
/// changes is retried within the caller's timeout.
class NabiEspSetupStatusPoller {
  NabiEspSetupStatusPoller({
    required NabiEspSetupStatusReader readStatus,
    Duration interval = const Duration(seconds: 1),
    Duration timeout = const Duration(minutes: 4),
    Future<void> Function(Duration duration)? delay,
    DateTime Function()? now,
  }) : _readStatus = readStatus,
       _interval = interval,
       _timeout = timeout,
       _delay = delay ?? _defaultDelay,
       _now = now ?? DateTime.now;

  final NabiEspSetupStatusReader _readStatus;
  final Duration _interval;
  final Duration _timeout;
  final Future<void> Function(Duration duration) _delay;
  final DateTime Function() _now;

  Future<Map<String, Object?>> waitUntilVoiceReady({
    required String deviceId,
  }) async {
    final deadline = _now().add(_timeout);
    while (_now().isBefore(deadline)) {
      Map<String, Object?>? status;
      try {
        status = await _readStatus();
      } on PlatformException catch (error) {
        if (error.code != 'nabi_network_error' &&
            error.code != 'esp_not_found') {
          rethrow;
        }
      }

      if (status != null) {
        if (status['device_id'] != deviceId) {
          throw PlatformException(code: 'esp_identity_changed');
        }
        switch (status['setup_state']) {
          case 'voice_ready':
            return status;
          case 'saving':
          case 'connecting_wifi':
          case 'authenticating_server':
            break;
          case 'failed':
            final code = status['error_code'];
            throw PlatformException(
              code: code is String && code.isNotEmpty ? code : 'setup_failed',
            );
          case 'idle':
            throw PlatformException(code: 'setup_restarted');
          default:
            throw PlatformException(code: 'setup_status_unavailable');
        }
      }

      final remaining = deadline.difference(_now());
      if (remaining <= Duration.zero) break;
      await _delay(remaining < _interval ? remaining : _interval);
    }
    throw PlatformException(code: 'setup_wait_timeout');
  }

  static Future<void> _defaultDelay(Duration duration) =>
      Future<void>.delayed(duration);
}
