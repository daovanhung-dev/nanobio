import 'package:flutter/material.dart';

import 'pwa_launch_context.dart';

class PwaInstallGate extends StatelessWidget {
  const PwaInstallGate({super.key, required this.child});

  final Widget child;

  @override
  Widget build(BuildContext context) {
    final path = Uri.base.path;
    if (path == '/admin' || path.startsWith('/admin/')) return child;
    if (!shouldPromptForIosHomeScreenInstall) return child;
    return MaterialApp(
      debugShowCheckedModeBanner: false,
      title: 'Cài NanoBio',
      theme: ThemeData(colorSchemeSeed: const Color(0xFF285CC5)),
      home: const _InstallInstructionsPage(),
    );
  }
}

class _InstallInstructionsPage extends StatelessWidget {
  const _InstallInstructionsPage();

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: SafeArea(
        child: Center(
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 520),
            child: ListView(
              padding: const EdgeInsets.fromLTRB(24, 32, 24, 28),
              children: const [
                Icon(Icons.phone_iphone_rounded, size: 52),
                SizedBox(height: 20),
                Text(
                  'Cài NanoBio lên Màn hình chính',
                  textAlign: TextAlign.center,
                  style: TextStyle(fontSize: 24, fontWeight: FontWeight.w700),
                ),
                SizedBox(height: 12),
                Text(
                  'Để giữ phiên đăng nhập, ảnh và dữ liệu giữa các lần mở, hãy cài NanoBio trước khi đăng nhập hoặc bắt đầu sử dụng.',
                  textAlign: TextAlign.center,
                  style: TextStyle(fontSize: 16, height: 1.5),
                ),
                SizedBox(height: 28),
                _InstallStep(
                  number: '1',
                  icon: Icons.ios_share_rounded,
                  text: 'Trong Safari, chạm nút Chia sẻ ở thanh công cụ.',
                ),
                SizedBox(height: 14),
                _InstallStep(
                  number: '2',
                  icon: Icons.add_box_outlined,
                  text: 'Chọn “Thêm vào Màn hình chính”, rồi xác nhận.',
                ),
                SizedBox(height: 14),
                _InstallStep(
                  number: '3',
                  icon: Icons.home_outlined,
                  text:
                      'Trở về Màn hình chính và mở biểu tượng NanoBio vừa cài.',
                ),
                SizedBox(height: 24),
                Text(
                  'Thông báo đẩy trên iPhone cần iOS 16.4 trở lên và cần được bật trong phần Cài đặt của NanoBio.',
                  textAlign: TextAlign.center,
                  style: TextStyle(fontSize: 13, height: 1.45),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

class _InstallStep extends StatelessWidget {
  const _InstallStep({
    required this.number,
    required this.icon,
    required this.text,
  });

  final String number;
  final IconData icon;
  final String text;

  @override
  Widget build(BuildContext context) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Row(
          children: [
            CircleAvatar(child: Text(number)),
            const SizedBox(width: 14),
            Icon(icon, size: 24),
            const SizedBox(width: 14),
            Expanded(child: Text(text, style: const TextStyle(height: 1.4))),
          ],
        ),
      ),
    );
  }
}
