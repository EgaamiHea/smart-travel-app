import 'package:material_ui/material_ui.dart';

import '../services/api.dart';

/// 机票页：搜索航班 → 比价列表 → 下单支付 → 退票。
class FlightPage extends StatefulWidget {
  const FlightPage({super.key});

  @override
  State<FlightPage> createState() => _FlightPageState();
}

class _FlightPageState extends State<FlightPage> {
  final _depCtrl = TextEditingController(text: '上海');
  final _arrCtrl = TextEditingController(text: '北京');
  final _dateCtrl = TextEditingController(text: '2026-12-20');
  final _nameCtrl = TextEditingController(text: '测试用户');
  final _idCtrl = TextEditingController(text: '310101199001011234');
  final _mobileCtrl = TextEditingController(text: '13800000000');

  List<dynamic> _flights = [];
  String _message = '';
  String _orderNo = '';
  bool _loading = false;
  bool _searched = false;

  Future<void> _search() async {
    setState(() => _loading = true);
    final (code, body) = await ApiClient.instance.post('/api/flight/search', {
      'dep_city': _depCtrl.text,
      'arr_city': _arrCtrl.text,
      'dep_date': _dateCtrl.text,
    });
    setState(() {
      _loading = false;
      if (code == 200 && body['code'] == 0) {
        // 契约：搜索响应 data 直接为航班数组（见 docs/api_flight_contract.md）
        _flights = (body['data'] ?? []) as List;
        _message = '';
        _searched = true;
      } else {
        _flights = [];
        _searched = false;
        _message = body['message'] ?? '搜索失败';
      }
    });
  }

  Future<void> _order(Map<String, dynamic> flight, String cabin) async {
    final (code, body) = await ApiClient.instance.post('/api/flight/orders', {
      'flight_no': flight['flight_no'],
      'cabin': cabin,
      // 契约：passengers 为 {name, id_card} 对象数组（见 docs/api_flight_contract.md）
      'passengers': [
        {'name': _nameCtrl.text, 'id_card': _idCtrl.text}
      ],
      'contact_mobile': _mobileCtrl.text,
    });
    setState(() {
      if (code == 200 && body['code'] == 0) {
        _orderNo = (body['data']['order_no'] ?? '') as String;
        _message = '下单成功：$_orderNo，金额 ${body['data']['total_amount']} 元';
      } else {
        _message = body['message'] ?? '下单失败';
      }
    });
  }

  Future<void> _pay() async {
    if (_orderNo.isEmpty) return;
    final (_, body) = await ApiClient.instance
        .post('/api/flight/orders/$_orderNo/pay', {'pay_method': 'BALANCE'});
    setState(() {
      _message = body['code'] == 0
          ? '支付成功，状态：${body['data']['status']}'
          : body['message'] ?? '支付失败';
    });
  }

  Future<void> _refund() async {
    if (_orderNo.isEmpty) return;
    final (_, body) =
        await ApiClient.instance.post('/api/flight/orders/$_orderNo/refund', {});
    setState(() {
      _message = body['code'] == 0
          ? '退票成功，退款：${body['data']['refund_amount']} 元'
          : body['message'] ?? '退票失败';
    });
  }

  @override
  Widget build(BuildContext context) {
    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        TextField(
          key: const Key('flight-dep'),
          controller: _depCtrl,
          decoration: const InputDecoration(labelText: '出发城市'),
        ),
        TextField(
          key: const Key('flight-arr'),
          controller: _arrCtrl,
          decoration: const InputDecoration(labelText: '到达城市'),
        ),
        TextField(
          key: const Key('flight-date'),
          controller: _dateCtrl,
          decoration: const InputDecoration(labelText: '出发日期'),
        ),
        TextField(
          key: const Key('flight-name'),
          controller: _nameCtrl,
          decoration: const InputDecoration(labelText: '乘机人姓名'),
        ),
        TextField(
          key: const Key('flight-id-card'),
          controller: _idCtrl,
          decoration: const InputDecoration(labelText: '乘机人证件号'),
        ),
        TextField(
          key: const Key('flight-mobile'),
          controller: _mobileCtrl,
          decoration: const InputDecoration(labelText: '联系手机'),
        ),
        const SizedBox(height: 12),
        FilledButton(
          key: const Key('flight-search-btn'),
          onPressed: _loading ? null : _search,
          child: Text(_loading ? '搜索中...' : '搜索航班'),
        ),
        if (_flights.isNotEmpty) ...[
          const SizedBox(height: 12),
          Text('航班列表（${_flights.length}）',
              style: Theme.of(context).textTheme.titleMedium),
          ..._flights.map((f) {
            final m = f as Map<String, dynamic>;
            final cabins = m['cabins'] as List? ?? [];
            return Card(
              key: Key('flight-item-${m['flight_no']}'),
              child: ListTile(
                title: Text(
                    '${m['flight_no']} ${m['dep_airport']}→${m['arr_airport']}'),
                subtitle: Text('${m['dep_time']}-${m['arr_time']} ${m['airline']} ${m['aircraft']}'),
                trailing: Column(
                  mainAxisAlignment: MainAxisAlignment.center,
                  children: [
                    for (final c in cabins)
                      TextButton(
                        onPressed: () => _order(m, (c as Map)['cabin'] as String),
                        child: Text('订 ${c['cabin']} ¥${c['price']}'),
                      ),
                  ],
                ),
              ),
            );
          }),
        ],
        if (_searched && _flights.isEmpty) ...[
          const SizedBox(height: 12),
          Text(
            '未找到 ${_depCtrl.text}→${_arrCtrl.text} 的航班，请更换城市或日期重试',
            key: const Key('flight-empty'),
            style: const TextStyle(color: Colors.grey),
          ),
        ],
        if (_message.isNotEmpty) ...[
          const SizedBox(height: 12),
          Semantics(
            label: '结果提示',
            child: Text(_message,
                key: const Key('flight-message'),
                style: const TextStyle(color: Colors.deepOrange)),
          ),
        ],
        if (_orderNo.isNotEmpty) ...[
          const SizedBox(height: 12),
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceEvenly,
            children: [
              FilledButton(
                  key: const Key('flight-pay-btn'),
                  onPressed: _pay,
                  child: const Text('支付')),
              OutlinedButton(
                  key: const Key('flight-refund-btn'),
                  onPressed: _refund,
                  child: const Text('退票')),
            ],
          ),
        ],
      ],
    );
  }
}
