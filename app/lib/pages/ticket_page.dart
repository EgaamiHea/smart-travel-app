import 'package:material_ui/material_ui.dart';

import '../services/api.dart';

/// 门票页：搜索景区 → 下单出票 → 支付 → 退款。
class TicketPage extends StatefulWidget {
  const TicketPage({super.key});

  @override
  State<TicketPage> createState() => _TicketPageState();
}

class _TicketPageState extends State<TicketPage> {
  final _cityCtrl = TextEditingController(text: '上海');
  final _dateCtrl = TextEditingController(text: '2026-12-21');
  final _visitorCtrl = TextEditingController(text: '测试用户');
  final _mobileCtrl = TextEditingController(text: '13800000000');
  final _qtyCtrl = TextEditingController(text: '1');

  List<dynamic> _products = [];
  String _message = '';
  String _orderNo = '';
  bool _loading = false;

  Future<void> _search() async {
    setState(() => _loading = true);
    final (code, body) = await ApiClient.instance.post('/api/ticket/search', {
      'city': _cityCtrl.text,
      'date': _dateCtrl.text,
    });
    setState(() {
      _loading = false;
      if (code == 200 && body['code'] == 0) {
        // 契约：搜索响应 data 直接为门票数组（见 docs/api_ticket_contract.md）
        _products = (body['data'] ?? []) as List;
        _message = '';
      } else {
        _products = [];
        _message = body['message'] ?? '搜索失败';
      }
    });
  }

  Future<void> _order(Map<String, dynamic> product) async {
    final (code, body) = await ApiClient.instance.post('/api/ticket/orders', {
      'product_id': product['product_id'],
      'visit_date': _dateCtrl.text,
      'quantity': int.tryParse(_qtyCtrl.text) ?? 1,
      'visitor_name': _visitorCtrl.text,
      'contact_mobile': _mobileCtrl.text,
    });
    setState(() {
      if (code == 200 && body['code'] == 0) {
        _orderNo = (body['data']['order_no'] ?? '') as String;
        _message = '下单成功：$_orderNo，总价 ${body['data']['total_amount']} 元';
      } else {
        _message = body['message'] ?? '下单失败';
      }
    });
  }

  Future<void> _pay() async {
    if (_orderNo.isEmpty) return;
    final (_, body) = await ApiClient.instance
        .post('/api/ticket/orders/$_orderNo/pay', {'pay_method': 'BALANCE'});
    setState(() {
      _message = body['code'] == 0
          ? '支付成功，状态：${body['data']['status']}'
          : body['message'] ?? '支付失败';
    });
  }

  Future<void> _refund() async {
    if (_orderNo.isEmpty) return;
    final (_, body) =
        await ApiClient.instance.post('/api/ticket/orders/$_orderNo/refund', {});
    setState(() {
      _message = body['code'] == 0
          ? '退款成功：${body['data']['refund_amount']} 元'
          : body['message'] ?? '退款失败';
    });
  }

  @override
  Widget build(BuildContext context) {
    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        TextField(
          key: const Key('ticket-city'),
          controller: _cityCtrl,
          decoration: const InputDecoration(labelText: '城市'),
        ),
        TextField(
          key: const Key('ticket-date'),
          controller: _dateCtrl,
          decoration: const InputDecoration(labelText: '游玩日期'),
        ),
        TextField(
          key: const Key('ticket-qty'),
          controller: _qtyCtrl,
          decoration: const InputDecoration(labelText: '数量'),
        ),
        const SizedBox(height: 12),
        FilledButton(
          key: const Key('ticket-search-btn'),
          onPressed: _loading ? null : _search,
          child: Text(_loading ? '搜索中...' : '搜索门票'),
        ),
        if (_products.isNotEmpty) ...[
          const SizedBox(height: 12),
          Text('门票列表（${_products.length}）',
              style: Theme.of(context).textTheme.titleMedium),
          ..._products.map((p) {
            final m = p as Map<String, dynamic>;
            return Card(
              key: Key('ticket-item-${m['product_id']}'),
              child: ListTile(
                title: Text('${m['name']}（${m['category']}）'),
                subtitle: Text('${m['city']} 评分 ${m['rating']} 库存 ${m['stock']}'),
                trailing: Column(
                  mainAxisAlignment: MainAxisAlignment.center,
                  children: [
                    Text('¥${m['price']}',
                        style: Theme.of(context).textTheme.titleMedium),
                    TextButton(
                      key: Key('ticket-order-${m['product_id']}'),
                      onPressed: () => _order(m),
                      child: const Text('购买'),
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
              key: const Key('ticket-message'),
              style: const TextStyle(color: Colors.deepOrange)),
        ],
        if (_orderNo.isNotEmpty) ...[
          const SizedBox(height: 12),
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceEvenly,
            children: [
              FilledButton(
                  key: const Key('ticket-pay-btn'),
                  onPressed: _pay,
                  child: const Text('支付')),
              OutlinedButton(
                  key: const Key('ticket-refund-btn'),
                  onPressed: _refund,
                  child: const Text('退款')),
            ],
          ),
        ],
      ],
    );
  }
}
