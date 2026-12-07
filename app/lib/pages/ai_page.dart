import 'package:material_ui/material_ui.dart';

import '../services/api.dart';

/// AI 助手页：自然语言行程规划（DeepSeek 代理 / mock 双模式）。
class AiPage extends StatefulWidget {
  const AiPage({super.key});

  @override
  State<AiPage> createState() => _AiPageState();
}

class _AiPageState extends State<AiPage> {
  final _queryCtrl = TextEditingController(
      text: '我想去上海玩 3 天，预算 3000 元，喜欢历史文化景点');
  final _cityCtrl = TextEditingController(text: '上海');
  final _daysCtrl = TextEditingController(text: '3');

  bool _loading = false;
  String _mode = '';
  Map<String, dynamic>? _planData;
  String _error = '';

  Future<void> _plan() async {
    setState(() {
      _loading = true;
      _planData = null;
      _error = '';
    });
    final (code, body) = await ApiClient.instance.post('/api/ai/plan', {
      'query': _queryCtrl.text,
      'city': _cityCtrl.text,
      'days': int.tryParse(_daysCtrl.text) ?? 3,
    });
    setState(() {
      _loading = false;
      if (code == 200 && body['code'] == 0) {
        _mode = (body['data']['mode'] ?? 'mock') as String;
        _planData = body['data']['plan'] as Map<String, dynamic>?;
      } else {
        _error = body['message'] ?? '规划失败';
      }
    });
  }

  @override
  Widget build(BuildContext context) {
    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        TextField(
          key: const Key('ai-query'),
          controller: _queryCtrl,
          maxLines: 2,
          decoration: const InputDecoration(labelText: '旅行需求'),
        ),
        Row(
          children: [
            Expanded(
              child: TextField(
                key: const Key('ai-city'),
                controller: _cityCtrl,
                decoration: const InputDecoration(labelText: '目的地'),
              ),
            ),
            const SizedBox(width: 12),
            Expanded(
              child: TextField(
                key: const Key('ai-days'),
                controller: _daysCtrl,
                decoration: const InputDecoration(labelText: '天数'),
              ),
            ),
          ],
        ),
        const SizedBox(height: 12),
        FilledButton.icon(
          key: const Key('ai-plan-btn'),
          onPressed: _loading ? null : _plan,
          icon: const Icon(Icons.auto_awesome),
          label: Text(_loading ? '规划中...' : '生成行程'),
        ),
        if (_planData != null) ...[
          const SizedBox(height: 16),
          Chip(
            key: const Key('ai-mode'),
            label: Text('模式：$_mode'),
          ),
          ...((_planData!['itinerary'] as List? ?? []).map((d) {
            final day = d as Map<String, dynamic>;
            return Card(
              key: Key('ai-day-${day['day']}'),
              child: ListTile(
                leading: const Icon(Icons.event),
                title: Text('${day['day']}'),
                subtitle: Text((day['items'] as List? ?? []).join('；')),
              ),
            );
          })),
          if (_planData!['tips'] != null)
            Padding(
              padding: const EdgeInsets.only(top: 8),
              child: Text(
                '提示：${(_planData!['tips'] as List).join('；')}',
                key: const Key('ai-tips'),
                style: const TextStyle(color: Colors.blueGrey),
              ),
            ),
        ],
        if (_error.isNotEmpty)
          Padding(
            padding: const EdgeInsets.only(top: 12),
            child: Text(_error,
                key: const Key('ai-error'),
                style: const TextStyle(color: Colors.deepOrange)),
          ),
      ],
    );
  }
}
