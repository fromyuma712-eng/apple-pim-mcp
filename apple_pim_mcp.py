#!/usr/bin/env python3
"""Local MCP server (stdio) for macOS Reminders and Notes.

Standard library only. Talks to the apps through JXA (osascript -l JavaScript);
arguments are passed as a JSON argv string, never interpolated into script text.
Deliberately exposes no delete operations.
"""
import json
import subprocess
import sys

PROTOCOL_VERSION = "2025-06-18"

# ---------- JXA scripts (each receives one JSON argument) ----------

JXA = {
"reminders_lists": r"""
function run(argv){
  const app = Application('Reminders');
  return JSON.stringify(app.lists().map(l => ({name: l.name(), id: l.id(),
    open_count: l.reminders.whose({completed: false}).length})));
}""",
"reminders_list": r"""
function run(argv){
  const a = JSON.parse(argv[0]);
  const app = Application('Reminders');
  const lists = a.list ? [app.lists.byName(a.list)] : app.lists();
  const out = [];
  for (const l of lists) {
    const rs = a.include_completed ? l.reminders : l.reminders.whose({completed: false});
    const names = rs.name(), ids = rs.id(), due = rs.dueDate(), body = rs.body(),
          done = rs.completed(), prio = rs.priority();
    for (let i = 0; i < names.length; i++) {
      out.push({list: l.name(), id: ids[i], title: names[i],
        due: due[i] ? due[i].toISOString() : null, notes: body[i] || null,
        completed: done[i], priority: prio[i]});
    }
  }
  return JSON.stringify(out);
}""",
"reminders_add": r"""
function run(argv){
  const a = JSON.parse(argv[0]);
  const app = Application('Reminders');
  const l = a.list ? app.lists.byName(a.list) : app.defaultList();
  const props = {name: a.title};
  if (a.notes) props.body = a.notes;
  if (a.due) props.dueDate = new Date(a.due);
  if (a.priority !== undefined) props.priority = a.priority;
  const r = app.Reminder(props);
  l.reminders.push(r);
  return JSON.stringify({created: true, list: l.name(), id: r.id(), title: r.name()});
}""",
"reminders_complete": r"""
function run(argv){
  const a = JSON.parse(argv[0]);
  const app = Application('Reminders');
  const r = app.reminders.byId(a.id);
  r.completed = (a.completed === undefined) ? true : a.completed;
  return JSON.stringify({id: r.id(), title: r.name(), completed: r.completed()});
}""",
"notes_folders": r"""
function run(argv){
  const app = Application('Notes');
  const out = [];
  for (const acc of app.accounts()) {
    for (const f of acc.folders()) {
      out.push({account: acc.name(), folder: f.name(), id: f.id(), count: f.notes.length});
    }
  }
  return JSON.stringify(out);
}""",
"notes_search": r"""
function run(argv){
  const a = JSON.parse(argv[0]);
  const app = Application('Notes');
  let ns;
  if (a.query) {
    ns = app.notes.whose({_or: [{name: {_contains: a.query}}, {plaintext: {_contains: a.query}}]});
  } else {
    ns = app.notes;
  }
  const names = ns.name(), ids = ns.id(), mod = ns.modificationDate();
  const seen = {}, rows = [];
  names.forEach((n, i) => { if (!seen[ids[i]]) { seen[ids[i]] = 1;
    rows.push({id: ids[i], title: n, modified: mod[i].toISOString()}); } });
  rows.sort((x, y) => y.modified.localeCompare(x.modified));
  return JSON.stringify(rows.slice(0, a.limit || 20));
}""",
"notes_read": r"""
function run(argv){
  const a = JSON.parse(argv[0]);
  const app = Application('Notes');
  const n = app.notes.byId(a.id);
  const res = {id: n.id(), title: n.name(), folder: n.container().name(),
    modified: n.modificationDate().toISOString(), text: n.plaintext()};
  if (a.html) res.html = n.body();
  return JSON.stringify(res);
}""",
"notes_create": r"""
function run(argv){
  const a = JSON.parse(argv[0]);
  const app = Application('Notes');
  let folder;
  if (a.folder) {
    const acc = a.account ? app.accounts.byName(a.account) : app.defaultAccount();
    folder = acc.folders.byName(a.folder);
  } else {
    folder = app.defaultAccount().defaultFolder();
  }
  const n = app.Note({body: a.html});
  folder.notes.push(n);
  return JSON.stringify({created: true, id: n.id(), title: n.name(), folder: folder.name()});
}""",
}


def run_jxa(name, args=None):
    proc = subprocess.run(
        ["osascript", "-l", "JavaScript", "-e", JXA[name], json.dumps(args or {}, ensure_ascii=False)],
        capture_output=True, text=True, timeout=120,
    )
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip() or "osascript failed")
    return proc.stdout.strip()


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def text_to_html(title, body):
    """Plain text / light Markdown (#, -, **) -> Notes HTML."""
    import re
    parts = [f"<div><h1>{esc(title)}</h1></div>"]
    for line in (body or "").splitlines():
        s = esc(line)
        s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
        m = re.match(r"^(#{1,3})\s+(.*)", s)
        if m:
            lvl = min(len(m.group(1)) + 1, 3)
            parts.append(f"<div><h{lvl}>{m.group(2)}</h{lvl}></div>")
        elif re.match(r"^\s*[-*]\s+", s):
            item = re.sub(r"^\s*[-*]\s+", "", s)
            parts.append(f"<ul><li>{item}</li></ul>")
        elif s.strip() == "":
            parts.append("<div><br></div>")
        else:
            parts.append(f"<div>{s}</div>")
    return "".join(parts)


# ---------- tool definitions ----------

def obj(props, required=()):
    return {"type": "object", "properties": props, "required": list(required)}


TOOLS = [
    {"name": "reminders_list_lists", "description": "リマインダーのリスト一覧（未完了件数付き）を返す。",
     "inputSchema": obj({})},
    {"name": "reminders_list", "description": "リマインダーを取得する。list省略で全リスト。既定は未完了のみ。",
     "inputSchema": obj({"list": {"type": "string"}, "include_completed": {"type": "boolean"}})},
    {"name": "reminders_add", "description": "リマインダーを追加する。dueはISO 8601（例 2026-09-26T09:00:00+09:00）。priority: 0なし/1高/5中/9低。",
     "inputSchema": obj({"title": {"type": "string"}, "list": {"type": "string"}, "due": {"type": "string"},
                         "notes": {"type": "string"}, "priority": {"type": "integer"}}, ["title"])},
    {"name": "reminders_complete", "description": "リマインダーを完了（completed=falseで未完了へ戻す）にする。idはreminders_listで得る。",
     "inputSchema": obj({"id": {"type": "string"}, "completed": {"type": "boolean"}}, ["id"])},
    {"name": "notes_list_folders", "description": "メモのアカウント・フォルダ一覧と件数を返す。",
     "inputSchema": obj({})},
    {"name": "notes_search", "description": "メモをタイトル・本文で検索し、更新日の新しい順に返す。query省略で最近のメモ。",
     "inputSchema": obj({"query": {"type": "string"}, "limit": {"type": "integer"}})},
    {"name": "notes_read", "description": "メモ本文をプレーンテキストで取得する（html=trueでHTMLも）。",
     "inputSchema": obj({"id": {"type": "string"}, "html": {"type": "boolean"}}, ["id"])},
    {"name": "notes_create", "description": "メモを新規作成する。bodyはプレーンテキストまたは簡易Markdown（#見出し・-箇条書き・**太字**）。folder省略で既定フォルダ。",
     "inputSchema": obj({"title": {"type": "string"}, "body": {"type": "string"},
                         "folder": {"type": "string"}, "account": {"type": "string"}}, ["title"])},
]


def call_tool(name, a):
    if name == "reminders_list_lists":
        return run_jxa("reminders_lists")
    if name == "reminders_list":
        return run_jxa("reminders_list", a)
    if name == "reminders_add":
        return run_jxa("reminders_add", a)
    if name == "reminders_complete":
        return run_jxa("reminders_complete", a)
    if name == "notes_list_folders":
        return run_jxa("notes_folders")
    if name == "notes_search":
        return run_jxa("notes_search", a)
    if name == "notes_read":
        return run_jxa("notes_read", a)
    if name == "notes_create":
        a = dict(a)
        a["html"] = text_to_html(a.pop("title"), a.pop("body", ""))
        return run_jxa("notes_create", a)
    raise ValueError(f"unknown tool: {name}")


# ---------- JSON-RPC over stdio ----------

def send(msg):
    sys.stdout.write(json.dumps(msg, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def handle(req):
    method, rid = req.get("method"), req.get("id")
    if rid is None:  # notification
        return
    if method == "initialize":
        pv = req.get("params", {}).get("protocolVersion", PROTOCOL_VERSION)
        send({"jsonrpc": "2.0", "id": rid, "result": {
            "protocolVersion": pv, "capabilities": {"tools": {}},
            "serverInfo": {"name": "apple-pim", "version": "1.0.0"}}})
    elif method == "ping":
        send({"jsonrpc": "2.0", "id": rid, "result": {}})
    elif method == "tools/list":
        send({"jsonrpc": "2.0", "id": rid, "result": {"tools": TOOLS}})
    elif method == "tools/call":
        p = req.get("params", {})
        try:
            text = call_tool(p.get("name"), p.get("arguments") or {})
            send({"jsonrpc": "2.0", "id": rid, "result": {"content": [{"type": "text", "text": text}]}})
        except Exception as e:  # report tool failures to the model, not as protocol errors
            send({"jsonrpc": "2.0", "id": rid, "result": {
                "content": [{"type": "text", "text": f"Error: {e}"}], "isError": True}})
    else:
        send({"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": f"Method not found: {method}"}})


def main():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError:
            send({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}})
            continue
        handle(req)


if __name__ == "__main__":
    main()
