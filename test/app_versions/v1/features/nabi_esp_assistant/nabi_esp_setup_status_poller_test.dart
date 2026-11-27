import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:nano_app/app_versions/v1/features/nabi_esp_assistant/data/services/nabi_esp_setup_status_poller.dart';

void main() {
  const deviceId = '0123456789abcdef0123456789abcdef';

  test(
    'waits for the authenticated voice channel before reporting ready',
    () async {
      var now = DateTime.utc(2026);
      var reads = 0;
      final poller = NabiEspSetupStatusPoller(
        readStatus: () async {
          reads++;
          return _status(switch (reads) {
            1 => 'connecting_wifi',
            2 => 'authenticating_server',
            _ => 'voice_ready',
          });
        },
        timeout: const Duration(seconds: 5),
        delay: (duration) async => now = now.add(duration),
        now: () => now,
      );

      final result = await poller.waitUntilVoiceReady(deviceId: deviceId);

      expect(result['setup_state'], 'voice_ready');
      expect(reads, 3);
    },
  );

  test('returns the firmware failure code to the app', () async {
    final poller = NabiEspSetupStatusPoller(
      readStatus: () async =>
          _status('failed', errorCode: 'wifi_connect_timeout'),
    );

    await expectLater(
      poller.waitUntilVoiceReady(deviceId: deviceId),
      throwsA(
        isA<PlatformException>().having(
          (error) => error.code,
          'code',
          'wifi_connect_timeout',
        ),
      ),
    );
  });

  test(
    'reports a setup restart instead of success when state returns to idle',
    () async {
      final poller = NabiEspSetupStatusPoller(
        readStatus: () async => _status('idle'),
      );

      await expectLater(
        poller.waitUntilVoiceReady(deviceId: deviceId),
        throwsA(
          isA<PlatformException>().having(
            (error) => error.code,
            'code',
            'setup_restarted',
          ),
        ),
      );
    },
  );
}

Map<String, Object?> _status(String state, {String? errorCode}) => {
  'device_id': '0123456789abcdef0123456789abcdef',
  'setup_state': state,
  if (errorCode != null) 'error_code': errorCode,
};
