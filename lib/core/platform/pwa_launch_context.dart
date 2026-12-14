import 'pwa_launch_context_stub.dart'
    if (dart.library.js_interop) 'pwa_launch_context_web.dart'
    as platform;

bool get shouldPromptForIosHomeScreenInstall =>
    platform.shouldPromptForIosHomeScreenInstall;
