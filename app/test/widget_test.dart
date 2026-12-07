// 冒烟测试：应用启动后四大业务入口可见。
import 'package:flutter_test/flutter_test.dart';

import 'package:travel_app/main.dart';

void main() {
  testWidgets('首页展示四个业务入口', (WidgetTester tester) async {
    await tester.pumpWidget(const TravelApp());

    expect(find.text('Smart Travel'), findsOneWidget);
    expect(find.text('机票'), findsOneWidget);
    expect(find.text('酒店'), findsOneWidget);
    expect(find.text('门票'), findsOneWidget);
    expect(find.text('AI 助手'), findsOneWidget);
  });
}
