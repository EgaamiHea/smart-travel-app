# 安全红线（common/safety）

> R-ENG-010 / R-ENG-011 的单一真相源。判定在 `qa_hooks/guard_env.py` 与 `qa_hooks/secret_scan.py`。

## 凭据与生产（R-ENG-010）
- 禁止写入 `.env` / `.env.prod*` 等凭据文件（guard_paths ask + secret_scan deny 双保险）。
- 禁止生产连接串、生产域名、`ENV=prod` 标识进入代码。
- 私钥、云厂商 AccessKey、PAT、JWT 字面量一律 deny；占位符（example/your-*/test_token）豁免。
- 凭据一律走环境变量 / `.env`（gitignore）；模板用 `.env.example`。

## 危险命令（R-ENG-011）
Bash 事件拦截：
- `--env prod` / 生产 namespace 操作
- `DROP TABLE` / `TRUNCATE TABLE`
- 无 WHERE 的 `DELETE FROM`
- 强推 main/master（`git push --force`）

## 豁免流程
确需执行上述操作：人工在受控环境操作，不在 Agent 会话内绕过钩子；
豁免必须在 PR/提交说明中显式声明理由与评审人。