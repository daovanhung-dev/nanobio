import 'package:web/web.dart' as web;

bool get shouldPromptForIosHomeScreenInstall {
  final navigator = web.window.navigator;
  final userAgent = navigator.userAgent;
  final isIos =
      RegExp(r'iPhone|iPad|iPod', caseSensitive: false).hasMatch(userAgent) ||
      (navigator.platform == 'MacIntel' && navigator.maxTouchPoints > 1);
  final isStandalone = web.window
      .matchMedia('(display-mode: standalone)')
      .matches;
  return isIos && !isStandalone;
}
