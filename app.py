from __future__ import annotations

import json
import re
import sqlite3
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse


BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "agent_learning.db"
STATIC_DIR = BASE_DIR / "static"


SEED_DOCS = [
    (
        "数据结构",
        "栈和队列",
        "栈是后进先出的线性结构，常用于函数调用、表达式求值、浏览器前进后退等场景。队列是先进先出的线性结构，常用于任务排队、消息队列和广度优先搜索。",
    ),
    (
        "数据库",
        "索引和查询优化",
        "数据库索引通过额外的数据结构提升查询速度。常见优化方法包括为高频查询字段建立索引、避免 select *、分析执行计划、减少全表扫描。",
    ),
    (
        "Linux",
        "常用排查命令",
        "Linux 服务排查常用 ps 查看进程，top 查看资源占用，netstat 或 ss 查看端口，tail -f 查看日志，grep 过滤关键字。",
    ),
    (
        "Web 后端",
        "JWT 权限认证",
        "JWT 常用于无状态登录认证。服务端签发 token，客户端请求时携带 token，后端校验签名、过期时间和用户角色，再决定接口访问权限。",
    ),
    (
        "AI Agent",
        "工具调用工作流",
        "AI Agent 通常先理解任务，再选择工具，读取工具返回结果，组织上下文，最后生成回答。优秀的 Agent 需要清晰的工具描述、可控的上下文和可追踪的执行日志。",
    ),
    (
        "AI Agent",
        "Context Engineering",
        "Context Engineering 关注如何把用户问题、系统规则、历史记忆、检索片段和工具结果组织成适合模型推理的上下文。它比单纯写 Prompt 更强调信息选择和结构化。",
    ),
    (
        "AI Agent",
        "Memory 记忆",
        "Agent Memory 可以记录用户偏好、长期事实和任务过程。常见做法是把短期对话、长期资料和可检索知识分开存储，回答前按需召回。",
    ),
]


STOPWORDS = {
    "什么",
    "如何",
    "怎么",
    "一个",
    "这个",
    "那个",
    "the",
    "and",
    "for",
    "with",
    "agent",
}


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with connect() as conn:
        conn.execute(
            """
            create table if not exists documents (
                id integer primary key autoincrement,
                course text not null,
                title text not null,
                content text not null
            )
            """
        )
        conn.execute(
            """
            create table if not exists conversations (
                id integer primary key autoincrement,
                question text not null,
                answer text not null,
                trace text not null,
                created_at text not null
            )
            """
        )
        count = conn.execute("select count(*) from documents").fetchone()[0]
        if count == 0:
            conn.executemany(
                "insert into documents(course, title, content) values (?, ?, ?)",
                SEED_DOCS,
            )


def tokenize(text: str) -> list[str]:
    words = re.findall(r"[A-Za-z0-9_]+|[\u4e00-\u9fff]{2,}", text.lower())
    tokens: list[str] = []
    for word in words:
        if word in STOPWORDS:
            continue
        if re.fullmatch(r"[\u4e00-\u9fff]{2,}", word):
            tokens.extend(word[i : i + 2] for i in range(max(1, len(word) - 1)))
        else:
            tokens.append(word)
    return tokens


def search_documents(question: str, limit: int = 3) -> list[dict]:
    q_tokens = tokenize(question)
    with connect() as conn:
        rows = conn.execute("select id, course, title, content from documents").fetchall()

    scored = []
    for row in rows:
        text = f"{row['course']} {row['title']} {row['content']}"
        doc_tokens = tokenize(text)
        score = sum(1 for token in q_tokens if token in doc_tokens)
        if any(word in text.lower() for word in re.findall(r"[A-Za-z]+", question.lower())):
            score += 1
        scored.append((score, row))

    results = []
    for score, row in sorted(scored, key=lambda item: item[0], reverse=True)[:limit]:
        if score <= 0 and results:
            continue
        results.append(
            {
                "id": row["id"],
                "course": row["course"],
                "title": row["title"],
                "content": row["content"],
                "score": score,
            }
        )
    return results


def build_context(question: str, docs: list[dict]) -> str:
    chunks = [f"用户问题：{question}", "可用资料："]
    for index, doc in enumerate(docs, 1):
        chunks.append(f"{index}. [{doc['course']}] {doc['title']}：{doc['content']}")
    chunks.append("回答要求：先给结论，再给步骤，最后给一个可继续追问的问题。")
    return "\n".join(chunks)


def generate_answer(question: str, docs: list[dict], context: str) -> str:
    if not docs:
        return "我没有在本地资料库中找到足够相关的内容。你可以先添加课程资料，再让我重新检索。"

    primary = docs[0]
    detail_lines = []
    for doc in docs:
        detail_lines.append(f"- 参考《{doc['title']}》：{doc['content']}")

    suggestions = suggest_followups(question, docs)
    return (
        f"结论：这个问题可以先从「{primary['title']}」入手理解。\n\n"
        f"学习步骤：\n"
        f"1. 先抓住核心概念：{primary['content']}\n"
        f"2. 再对照相关资料补充细节：\n" + "\n".join(detail_lines) + "\n"
        f"3. 最后自己用一句话复述，并尝试写一个小例子验证理解。\n\n"
        f"建议追问：{suggestions[0]}"
    )


def suggest_followups(question: str, docs: list[dict]) -> list[str]:
    if not docs:
        return ["我应该先补充哪些学习资料？"]
    title = docs[0]["title"]
    return [
        f"{title} 在实际项目里怎么使用？",
        f"帮我用更简单的话解释 {title}",
        f"根据 {title} 给我出 3 道练习题",
    ]


def run_agent(question: str) -> dict:
    trace = []
    trace.append(
        {
            "step": "理解任务",
            "tool": "planner",
            "detail": "识别用户要学习的主题，并决定先检索本地课程资料。",
        }
    )
    docs = search_documents(question)
    trace.append(
        {
            "step": "调用工具",
            "tool": "search_documents",
            "detail": f"从 SQLite 资料库检索到 {len(docs)} 条相关内容。",
            "data": docs,
        }
    )
    context = build_context(question, docs)
    trace.append(
        {
            "step": "组织上下文",
            "tool": "build_context",
            "detail": "把用户问题、检索片段和回答格式组装成结构化上下文。",
            "data": context,
        }
    )
    answer = generate_answer(question, docs, context)
    trace.append(
        {
            "step": "生成回答",
            "tool": "answer_generator",
            "detail": "基于检索结果生成学习步骤和追问建议。",
        }
    )
    with connect() as conn:
        conn.execute(
            "insert into conversations(question, answer, trace, created_at) values (?, ?, ?, ?)",
            (question, answer, json.dumps(trace, ensure_ascii=False), datetime.now().isoformat(timespec="seconds")),
        )
    return {"answer": answer, "trace": trace, "suggestions": suggest_followups(question, docs)}


def add_document(course: str, title: str, content: str) -> dict:
    with connect() as conn:
        cursor = conn.execute(
            "insert into documents(course, title, content) values (?, ?, ?)",
            (course.strip(), title.strip(), content.strip()),
        )
    return {"id": cursor.lastrowid, "course": course, "title": title, "content": content}


def list_documents() -> list[dict]:
    with connect() as conn:
        rows = conn.execute("select id, course, title, content from documents order by id desc").fetchall()
    return [dict(row) for row in rows]


def history() -> list[dict]:
    with connect() as conn:
        rows = conn.execute(
            "select question, answer, created_at from conversations order by id desc limit 8"
        ).fetchall()
    return [dict(row) for row in rows]


class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/":
            return self.serve_file(STATIC_DIR / "index.html", "text/html; charset=utf-8")
        if parsed.path == "/api/documents":
            return self.send_json({"documents": list_documents()})
        if parsed.path == "/api/history":
            return self.send_json({"history": history()})
        if parsed.path.startswith("/static/"):
            name = parsed.path.replace("/static/", "", 1)
            content_type = "text/css" if name.endswith(".css") else "application/javascript"
            return self.serve_file(STATIC_DIR / name, content_type)
        self.send_error(404)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        payload = self.read_json()
        if parsed.path == "/api/ask":
            question = (payload.get("question") or "").strip()
            if not question:
                return self.send_json({"error": "请输入学习问题。"}, 400)
            return self.send_json(run_agent(question))
        if parsed.path == "/api/documents":
            required = ["course", "title", "content"]
            if any(not (payload.get(key) or "").strip() for key in required):
                return self.send_json({"error": "课程、标题和内容都不能为空。"}, 400)
            return self.send_json({"document": add_document(payload["course"], payload["title"], payload["content"])})
        self.send_error(404)

    def read_json(self) -> dict:
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length).decode("utf-8") if length else "{}"
        return json.loads(raw or "{}")

    def serve_file(self, path: Path, content_type: str) -> None:
        if not path.exists() or not path.is_file():
            self.send_error(404)
            return
        body = path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def send_json(self, payload: dict, status: int = 200) -> None:
        body = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt: str, *args) -> None:
        print(f"[agent-demo] {self.address_string()} - {fmt % args}")


def main() -> None:
    init_db()
    server = ThreadingHTTPServer(("127.0.0.1", 8787), Handler)
    print("AI Agent 学习助手 Demo 已启动：http://127.0.0.1:8787")
    server.serve_forever()


if __name__ == "__main__":
    main()
