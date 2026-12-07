import 'package:material_ui/material_ui.dart';

import 'ai_page.dart';
import 'flight_page.dart';
import 'hotel_page.dart';
import 'ticket_page.dart';

/// 首页：业务入口导航 + 底部 Tab。
class HomePage extends StatefulWidget {
  const HomePage({super.key});

  @override
  State<HomePage> createState() => _HomePageState();
}

class _HomePageState extends State<HomePage> {
  int _index = 0;

  static const _tabs = <Widget>[
    FlightPage(),
    HotelPage(),
    TicketPage(),
    AiPage(),
  ];

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Smart Travel')),
      body: IndexedStack(index: _index, children: _tabs),
      bottomNavigationBar: NavigationBar(
        selectedIndex: _index,
        onDestinationSelected: (i) => setState(() => _index = i),
        destinations: const [
          NavigationDestination(
            key: Key('nav-flight'),
            icon: Icon(Icons.flight_takeoff),
            label: '机票',
          ),
          NavigationDestination(
            key: Key('nav-hotel'),
            icon: Icon(Icons.hotel),
            label: '酒店',
          ),
          NavigationDestination(
            key: Key('nav-ticket'),
            icon: Icon(Icons.confirmation_number),
            label: '门票',
          ),
          NavigationDestination(
            key: Key('nav-ai'),
            icon: Icon(Icons.smart_toy),
            label: 'AI 助手',
          ),
        ],
      ),
    );
  }
}
