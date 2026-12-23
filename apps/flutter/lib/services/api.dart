import 'dart:convert';

import 'package:http/http.dart' as http;

/// API 客户端：封装 Mock 后端调用。
///
/// 环境地址与 Token 通过编译期变量注入，禁止硬编码：
///   flutter run --dart-define=API_BASE_URL=http://127.0.0.1:8000 \
///               --dart-define=API_TOKEN=dev-token
class ApiClient {
  ApiClient._();

  static final ApiClient instance = ApiClient._();

  static const String baseUrl = String.fromEnvironment(
    'API_BASE_URL',
    defaultValue: 'http://127.0.0.1:8000',
  );
  static const String token = String.fromEnvironment(
    'API_TOKEN',
    defaultValue: 'dev-token',
  );

  Map<String, String> get _headers => {
        'Content-Type': 'application/json',
        'Authorization': 'Bearer $token',
      };

  /// 统一请求：返回 (statusCode, body)。
  Future<(int, Map<String, dynamic>)> post(
    String path,
    Map<String, dynamic> payload,
  ) async {
    final resp = await http.post(
      Uri.parse('$baseUrl$path'),
      headers: _headers,
      body: jsonEncode(payload),
    );
    return (resp.statusCode, _decode(resp));
  }

  Future<(int, Map<String, dynamic>)> get(String path) async {
    final resp = await http.get(Uri.parse('$baseUrl$path'), headers: _headers);
    return (resp.statusCode, _decode(resp));
  }

  Map<String, dynamic> _decode(http.Response resp) {
    try {
      return jsonDecode(utf8.decode(resp.bodyBytes)) as Map<String, dynamic>;
    } catch (_) {
      return {'code': -1, 'message': 'invalid json', 'data': null};
    }
  }
}
