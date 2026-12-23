import 'package:flutter/semantics.dart';
import 'package:material_ui/material_ui.dart';

import 'pages/home_page.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  // 强制开启语义树：Web 端（Wasm 渲染）将语义节点输出为 DOM 元素（aria-label），
  // 供 Playwright 通过 get_by_label / get_by_role 定位，是 UI 自动化可行性的前提。
  SemanticsBinding.instance.ensureSemantics();
  runApp(const TravelApp());
}

/// 应用根组件：主题 + 首页。
class TravelApp extends StatelessWidget {
  const TravelApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'Smart Travel',
      debugShowCheckedModeBanner: false,
      theme: ThemeData(
        colorScheme: ColorScheme.fromSeed(seedColor: Colors.blue),
        useMaterial3: true,
      ),
      home: const HomePage(),
    );
  }
}
