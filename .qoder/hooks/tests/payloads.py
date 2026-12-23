"""共享 payload 构造器（独立模块，避免与tests/conftest.py 模块名冲突）。"""


def write_payload(path, content="", tool="Write"):
    """构造"将要写文件"的内部 payload。"""
    return {"event": "pre_tool_use", "tool_name": tool,
            "tool_input": {"file_path": path, "content": content}}


def bash_payload(command):
    return {"event": "pre_tool_use", "tool_name": "Bash",
            "tool_input": {"command": command}}


def post_payload(path):
    return {"event": "post_tool_use", "tool_name": "Write",
            "tool_input": {"file_path": path}}