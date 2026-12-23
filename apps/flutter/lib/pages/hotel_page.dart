import 'package:material_ui/material_ui.dart';

import '../services/api.dart';

/// 酒店页：搜索 → 筛选比价 → 下单支付 → 点评。
class HotelPage extends StatefulWidget {
  const HotelPage({super.key});

  @override
  State<HotelPage> createState() => _HotelPageState();
}

class _HotelPageState extends State<HotelPage> {
  final _cityCtrl = TextEditingController(text: '上海');
  final _checkInCtrl = TextEditingController(text: '2026-12-20');
  final _checkOutCtrl = TextEditingController(text: '2026-12-22');
  final _guestCtrl = TextEditingController(text: '测试用户');
  final _mobileCtrl = TextEditingController(text: '13800000000');

  List<dynamic> _hotels = [];
  String _message = '';
  String _orderNo = '';
  String _hotelName = '';
  bool _checkedIn = false;
  bool _loading = false;

  Future<void> _search() async {
    setState(() => _loading = true);
    final (code, body) = await ApiClient.instance.post('/api/hotel/search', {
      'city': _cityCtrl.text,
      'check_in': _checkInCtrl.text,
      'check_out': _checkOutCtrl.text,
    });
    setState(() {
      _loading = false;
      if (code == 200 && body['code'] == 0) {
        // 契约：搜索响应 data 直接为酒店数组（见 docs/api_hotel_contract.md）
        _hotels = (body['data'] ?? []) as List;
        _message = '';
      } else {
        _hotels = [];
        _message = body['message'] ?? '搜索失败';
      }
    });
  }

  Future<void> _order(Map<String, dynamic> hotel) async {
    // 搜索列表不含房型，需先查详情取第一个房型再下单
    final (detailCode, detailBody) =
        await ApiClient.instance.get('/api/hotel/${hotel['hotel_id']}');
    if (detailCode != 200 || detailBody['code'] != 0) {
      setState(() => _message = detailBody['message'] ?? '查询房型失败');
      return;
    }
    final rooms = (detailBody['data']['rooms'] ?? []) as List;
    if (rooms.isEmpty) {
      setState(() => _message = '该酒店无可用房型');
      return;
    }
    final room = rooms.first as Map<String, dynamic>;
    final (code, body) = await ApiClient.instance.post('/api/hotel/orders', {
      'hotel_id': hotel['hotel_id'],
      'room_id': room['room_id'],
      'check_in': _checkInCtrl.text,
      'check_out': _checkOutCtrl.text,
      'guest_name': _guestCtrl.text,
      'contact_mobile': _mobileCtrl.text,
      'rooms': 1,
    });
    setState(() {
      if (code == 200 && body['code'] == 0) {
        _orderNo = (body['data']['order_no'] ?? '') as String;
        _hotelName = (hotel['name'] ?? '') as String;
        _message = '下单成功：$_orderNo，总价 ${body['data']['total_amount']} 元';
      } else {
        _message = body['message'] ?? '下单失败';
      }
    });
  }

  Future<void> _pay() async {
    if (_orderNo.isEmpty) return;
    final (_, body) = await ApiClient.instance
        .post('/api/hotel/orders/$_orderNo/pay', {'pay_method': 'BALANCE'});
    setState(() {
      _message = body['code'] == 0
          ? '支付成功，状态：${body['data']['status']}'
          : body['message'] ?? '支付失败';
    });
  }

  Future<void> _checkout() async {
    if (_orderNo.isEmpty) return;
    final (_, body) = await ApiClient.instance
        .post('/api/hotel/orders/$_orderNo/checkout', {});
    setState(() {
      if (body['code'] == 0) {
        _checkedIn = true;
        _message = '入住完成，状态：${body['data']['status']}';
      } else {
        _message = body['message'] ?? '入住失败';
      }
    });
  }

  Future<void> _review() async {
    if (_orderNo.isEmpty) return;
    final (_, body) = await ApiClient.instance.post(
        '/api/hotel/orders/$_orderNo/review', {'rating': 5, 'content': '体验很好'});
    setState(() {
      _message = body['code'] == 0
          ? '点评成功（$_hotelName 5 星）'
          : body['message'] ?? '点评失败';
    });
  }

  @override
  Widget build(BuildContext context) {
    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        TextField(
          key: const Key('hotel-city'),
          controller: _cityCtrl,
          decoration: const InputDecoration(labelText: '城市'),
        ),
        TextField(
          key: const Key('hotel-check-in'),
          controller: _checkInCtrl,
          decoration: const InputDecoration(labelText: '入住日期'),
        ),
        TextField(
          key: const Key('hotel-check-out'),
          controller: _checkOutCtrl,
          decoration: const InputDecoration(labelText: '离店日期'),
        ),
        const SizedBox(height: 12),
        FilledButton(
          key: const Key('hotel-search-btn'),
          onPressed: _loading ? null : _search,
          child: Text(_loading ? '搜索中...' : '搜索酒店'),
        ),
        if (_hotels.isNotEmpty) ...[
          const SizedBox(height: 12),
          Text('酒店列表（${_hotels.length}）',
              style: Theme.of(context).textTheme.titleMedium),
          ..._hotels.map((h) {
            final m = h as Map<String, dynamic>;
            return Card(
              key: Key('hotel-item-${m['hotel_id']}'),
              child: ListTile(
                title: Text('${m['name']}（${m['star']}星）'),
                subtitle: Text('${m['address']} 评分 ${m['rating']}'),
                trailing: Column(
                  mainAxisAlignment: MainAxisAlignment.center,
                  children: [
                    Text('¥${m['min_price']}/晚起',
                        style: Theme.of(context).textTheme.titleMedium),
                    TextButton(
                      key: Key('hotel-order-${m['hotel_id']}'),
                      onPressed: () => _order(m),
                      child: const Text('预订'),
                    ),
                  ],
                ),
              ),
            );
          }),
        ],
        if (_message.isNotEmpty) ...[
          const SizedBox(height: 12),
          Text(_message,
              key: const Key('hotel-message'),
              style: const TextStyle(color: Colors.deepOrange)),
        ],
        if (_orderNo.isNotEmpty) ...[
          const SizedBox(height: 12),
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceEvenly,
            children: [
              FilledButton(
                  key: const Key('hotel-pay-btn'),
                  onPressed: _pay,
                  child: const Text('支付')),
              OutlinedButton(
                  key: const Key('hotel-checkout-btn'),
                  onPressed: _checkout,
                  child: const Text('入住')),
              if (_checkedIn)
                OutlinedButton(
                    key: const Key('hotel-review-btn'),
                    onPressed: _review,
                    child: const Text('点评')),
            ],
          ),
        ],
      ],
    );
  }
}
