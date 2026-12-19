#!/usr/bin/env python3
"""错题成长舱 - 本地绿色桌面程序入口。

启动：python app.py  或双击“启动.bat”
浏览器打开 http://127.0.0.1:8765  数据全部保存在本目录 data/ 中。
"""
from __future__ import annotations

import json
import mimetypes
import os
import random
import sqlite3
import string
import sys
import traceback
import urllib.parse
import urllib.request
import webbrowser
from datetime import datetime
from email.parser import BytesParser
from email.policy import default as email_policy
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import ai
import ai_smart
import core
import pet

ROOT = Path(__file__).resolve().parent
WEB = ROOT / "web"
PORT = int(os.environ.get("CUO_TI_PORT", "8765"))


class Handler(BaseHTTPRequestHandler):
    server_version = "CuotiGrowth/1.0"

    # ------------------------------------------------------------ 基础设施
    def log_message(self, fmt, *args):
        if os.environ.get("CUO_TI_DEBUG"):
            super().log_message(fmt, *args)

    def _send(self, status: int, body: bytes, ctype: str, headers: dict | None = None):
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def json_out(self, data, status: int = 200):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self._send(status, body, "application/json; charset=utf-8")

    def error_out(self, message: str, status: int = 400):
        self.json_out({"error": message}, status)

    def body_json(self) -> dict:
        length = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(length) if length else b"{}"
        try:
            return json.loads(raw.decode("utf-8") or "{}")
        except json.JSONDecodeError as exc:
            raise ValueError(f"请求体不是合法 JSON: {exc}") from exc

    def multipart(self) -> dict[str, tuple[str, bytes]]:
        """返回 {字段名: (文件名, 内容)}，使用标准库解析 multipart/form-data。"""
        ctype = self.headers.get("Content-Type", "")
        if "multipart/form-data" not in ctype:
            raise ValueError("请求不是 multipart/form-data")
        length = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(length)
        msg = BytesParser(policy=email_policy).parsebytes(
            ("Content-Type: " + ctype + "\r\nMIME-Version: 1.0\r\n\r\n").encode() + raw
        )
        result = {}
        for part in msg.iter_parts():
            name = part.get_param("name", header="content-disposition")
            if not name:
                continue
            result[name] = (part.get_filename() or "", part.get_payload(decode=True) or b"")
        return result

    def route(self) -> tuple[str, dict]:
        parsed = urllib.parse.urlparse(self.path)
        return parsed.path, urllib.parse.parse_qs(parsed.query)

    def q(self, params: dict, key: str, default: str = "") -> str:
        values = params.get(key)
        return values[0] if values else default

    @staticmethod
    def to_int(value, default: int = 0) -> int:
        """把请求体里的 id 安全转成整数；null / 数组 / 非法字符串一律按 0 处理，不抛 500。"""
        try:
            return int(value)
        except (TypeError, ValueError):
            return default

    # ------------------------------------------------------------ 静态页面
    def serve_static(self, path: str):
        if path in ("/", "/index.html"):
            target = WEB / "index.html"
        else:
            rel = urllib.parse.unquote(path.lstrip("/"))
            target = (WEB / rel).resolve()
            if not target.is_relative_to(WEB.resolve()):
                return self.error_out("禁止访问", 403)
        if not target.exists() or not target.is_file():
            return self.error_out("页面不存在", 404)
        ctype = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
        if "text" in ctype or "javascript" in ctype:
            ctype += "; charset=utf-8"
        self._send(200, target.read_bytes(), ctype)

    # ------------------------------------------------------------ API
    def do_GET(self):
        path, params = self.route()
        try:
            # 上传的照片保存在 data/images/，前端预览与题目详情都需要能读取
            if path.startswith("/images/"):
                name = urllib.parse.unquote(path[len("/images/"):])
                if not name or name != Path(name).name or ".." in name:
                    return self.error_out("图片路径无效", 400)
                target = core.IMAGE_DIR / name
                if not target.is_file():
                    return self.error_out("图片不存在", 404)
                ctype = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
                return self._send(200, target.read_bytes(), ctype)

            if not path.startswith("/api/"):
                return self.serve_static(path)

            if path == "/api/ping":
                return self.json_out({"ok": True, "time": core.now_str()})
            if path == "/api/meta":
                grade = core.normalize_grade(self.q(params, "grade", "6"))
                return self.json_out({
                    "grades": list(range(1, 10)),
                    "subjects": core.SUBJECTS,
                    "subjects_for_grade": core.subjects_for(grade),
                    "stage": core.stage_of(grade),
                })
            if path == "/api/overview":
                grade = int(self.q(params, "grade", "0")) or None
                return self.json_out(core.overview(grade, self.q(params, "subject") or None))
            if path == "/api/questions":
                filters = {
                    "subject": self.q(params, "subject"),
                    "grade": self.q(params, "grade"),
                    "status": self.q(params, "status"),
                    "tag": self.q(params, "tag"),
                    "q": self.q(params, "q"),
                    "limit": self.q(params, "limit", "300"),
                }
                return self.json_out({"items": core.list_questions(filters)})
            if path == "/api/question":
                item = core.get_question(int(self.q(params, "id", "0")))
                return self.json_out(item or {"error": "题目不存在"}, 200 if item else 404)
            if path == "/api/weak":
                return self.json_out({"items": core.weak_points(
                    self.q(params, "subject") or None,
                    int(self.q(params, "grade", "0")) or None,
                    int(self.q(params, "limit", "10")),
                )})
            if path == "/api/due":
                return self.json_out({"items": core.due_questions(
                    int(self.q(params, "limit", "20")),
                    int(self.q(params, "grade", "0")) or None,
                )})
            if path == "/api/variants":
                tags = [t for t in self.q(params, "tags").split(",") if t]
                qid = int(self.q(params, "qid", "0")) or None
                items = core.generate_variants(
                    qid, self.q(params, "subject", "数学"),
                    int(self.q(params, "grade", "0")) or None, tags,
                    int(self.q(params, "count", "3")),
                )
                return self.json_out({"items": items})
            if path == "/api/bank":
                tags = [t for t in self.q(params, "tag").split(",") if t]
                items = core.search_bank(
                    self.q(params, "subject", "数学"),
                    int(self.q(params, "grade", "0")) or None, tags,
                    int(self.q(params, "limit", "20")),
                )
                bank_path = core.current_bank_path()
                return self.json_out({
                    "items": items,
                    "bank_count": len(core.load_bank()),
                    "bank_path": str(bank_path) if bank_path else "",
                })
            if path == "/api/papers":
                return self.json_out({"items": core.list_papers()})
            if path == "/api/paper":
                paper = core.get_paper(int(self.q(params, "id", "0")))
                if not paper:
                    return self.error_out("试卷不存在", 404)
                if self.q(params, "view") == "json":
                    return self.json_out(paper)
                answers_param = params.get("answers")
                show_answers = None if answers_param is None else answers_param[0] == "1"
                if self.q(params, "download") == "1":
                    # 直接在内存中渲染下载，不再写盘累积文件
                    html_bytes = core.render_paper_html(paper, show_answers).encode("utf-8")
                    fname = f"paper_{paper['id']}{'_answer' if show_answers else ''}.html"
                    return self._send(200, html_bytes, "text/html; charset=utf-8",
                                      {"Content-Disposition": f'attachment; filename="{fname}"'})
                html_text = core.render_paper_html(paper, show_answers)
                return self._send(200, html_text.encode("utf-8"), "text/html; charset=utf-8")
            if path == "/api/ai/status":
                s = core.get_settings()
                vision = s.get("ai_vision_model") or s.get("ai_model")
                return self.json_out({
                    "ready": ai.enabled() and bool(vision),
                    "smart_ready": ai_smart.enabled(),
                    "configured": bool(s.get("ai_api_key") and s.get("ai_base_url")),
                })
            if path == "/api/variants/ai":
                qid = int(self.q(params, "qid", "0"))
                if not qid:
                    return self.error_out("缺少题目 id")
                return self.json_out({"items": core.list_variants(qid)})
            if path == "/api/animation":
                qid = int(self.q(params, "qid", "0"))
                if not qid:
                    return self.error_out("缺少题目 id")
                cached = core.get_animation(qid)
                if not cached:
                    return self.json_out({"ok": False, "svg": "", "narration": [], "cached": False})
                return self.json_out({"ok": True, "svg": cached["svg"],
                                      "narration": cached["narration"], "cached": True})
            if path == "/api/settings":
                s = core.get_settings()
                s["ai_api_key_set"] = bool(s.get("ai_api_key"))
                s["ai_api_key"] = "********" if s.get("ai_api_key") else ""
                return self.json_out(s)
            if path == "/api/pet":
                return self.json_out(pet.get_pet())
            if path == "/api/pet/quest":
                return self.json_out(pet.week_quest())
            return self.error_out("接口不存在", 404)
        except (ValueError, RuntimeError) as exc:
            # 用户输入、配置或资源缺失类错误属于客户端可修正问题，不应当报 500
            return self.error_out(str(exc), 400)
        except sqlite3.IntegrityError:
            # AI 生成期间题目被删除等并发场景：关联记录已不存在，属于可重试的冲突
            return self.error_out("题目或关联记录已不存在，请刷新后重试", 409)
        except Exception as exc:
            traceback.print_exc()
            return self.error_out(str(exc), 500)

    def do_POST(self):
        path, params = self.route()
        try:
            if path == "/api/questions":
                data = self.body_json()
                res = core.save_question(data)
                if isinstance(res, dict):
                    # 附带宠物奖励信息
                    return self.json_out({**res, "ok": True})
                return self.json_out({"id": res, "ok": True})
            if path == "/api/upload-image":
                parts = self.multipart()
                filename, content = parts.get("file", ("", b""))
                if not content:
                    return self.error_out("没有收到图片内容")
                if len(content) > 25 * 1024 * 1024:
                    return self.error_out("图片超过 25MB，请压缩后上传")
                ext = Path(filename).suffix.lower()
                if ext not in (".jpg", ".jpeg", ".png", ".webp", ".bmp"):
                    ext = ".jpg"
                name = datetime.now().strftime("%Y%m%d_%H%M%S") + "_" + \
                    "".join(random.choices(string.ascii_lowercase + string.digits, k=5)) + ext
                target = core.IMAGE_DIR / name
                target.write_bytes(content)
                return self.json_out({"path": f"images/{name}", "ok": True})
            if path == "/api/ai/analyze":
                data = self.body_json()
                rel = data.get("image_path", "")
                if not rel or ".." in rel:
                    return self.error_out("图片路径无效")
                # 仅允许读取 IMAGE_DIR 下的图片文件，防止任意文件读取
                if not rel.startswith("images/"):
                    return self.error_out("图片路径无效：必须以 images/ 开头")
                im = (core.IMAGE_DIR / rel[len("images/"):]).resolve()
                if not im.is_relative_to(core.IMAGE_DIR.resolve()):
                    return self.error_out("图片路径无效")
                if not im.exists() or not im.is_file():
                    return self.error_out("图片不存在，请重新上传")
                result = ai.analyze_image(
                    im, data.get("subject", ""), core.normalize_grade(data.get("grade"))
                )
                return self.json_out(result)
            if path == "/api/ai/explain":
                data = self.body_json()
                q = core.get_question(self.to_int(data.get("id")))
                if not q:
                    return self.error_out("题目不存在", 404)
                return self.json_out({"text": ai.explain(q, data.get("focus", ""))})
            if path == "/api/ai/test":
                return self.json_out(ai.test_connection())
            if path == "/api/ai/variant":
                data = self.body_json()
                q = core.get_question(self.to_int(data.get("id")))
                if not q:
                    return self.error_out("题目不存在", 404)
                difficulty = str(data.get("difficulty", "medium"))
                item = ai_smart.generate_variant_ai(q, difficulty, str(data.get("focus", "")))
                vid = core.save_variant(q["id"], item)
                return self.json_out({"ok": True, "id": vid, "item": {**item, "id": vid}})
            if path == "/api/ai/variant/grade":
                data = self.body_json()
                vid = self.to_int(data.get("id"))
                if not vid:
                    return self.error_out("缺少变式题 id")
                row = core.grade_variant(vid, bool(data.get("correct")), str(data.get("answer", "")))
                if not row:
                    return self.error_out("变式题不存在", 404)
                return self.json_out({"ok": True, "item": row})
            if path == "/api/ai/animation":
                data = self.body_json()
                q = core.get_question(self.to_int(data.get("id")))
                if not q:
                    return self.error_out("题目不存在", 404)
                force = bool(data.get("force"))
                if not force:
                    cached = core.get_animation(q["id"])
                    if cached:
                        return self.json_out({"ok": True, "svg": cached["svg"],
                                              "narration": cached["narration"], "cached": True})
                result = ai_smart.generate_animation(q)
                core.save_animation(q["id"], result["svg"], result["narration"])
                return self.json_out({"ok": True, "svg": result["svg"],
                                      "narration": result["narration"], "cached": False})
            if path == "/api/settings":
                core.set_settings(self.body_json())
                return self.json_out({"ok": True})
            if path == "/api/pet/adopt":
                data = self.body_json()
                return self.json_out(pet.adopt(
                    str(data.get("species", "")), str(data.get("name", ""))))
            if path == "/api/pet/switch":
                data = self.body_json()
                name = data.get("name")
                return self.json_out(pet.switch_species(
                    str(data.get("species", "")),
                    None if name is None else str(name)))
            if path == "/api/pet/buy":
                data = self.body_json()
                return self.json_out(pet.buy(str(data.get("item_id", ""))))
            if path == "/api/practice":
                data = self.body_json()
                result = core.record_practice(
                    self.to_int(data.get("id")), bool(data.get("correct")),
                    str(data.get("answer", "")), str(data.get("kind", "练习")),
                )
                return self.json_out(result)
            if path == "/api/paper":
                pid = core.create_paper(self.body_json())
                return self.json_out({"id": pid, "ok": True})
            if path == "/api/backup":
                rel = core.export_backup()
                return self.json_out({"path": rel, "ok": True})
            if path == "/api/restore":
                parts = self.multipart()
                filename, content = parts.get("file", ("", b""))
                if not content:
                    return self.error_out("没有收到备份文件")
                name = datetime.now().strftime("%Y%m%d_%H%M%S") + "_restore.zip"
                tmp = core.DATA / name
                tmp.write_bytes(content)
                try:
                    result = core.import_backup(tmp)
                finally:
                    tmp.unlink(missing_ok=True)
                return self.json_out(result)
            return self.error_out("接口不存在", 404)
        except (ValueError, RuntimeError) as exc:
            # 用户输入、配置或资源缺失类错误属于客户端可修正问题，不应当报 500
            return self.error_out(str(exc), 400)
        except sqlite3.IntegrityError:
            # AI 生成期间题目被删除等并发场景：关联记录已不存在，属于可重试的冲突
            return self.error_out("题目或关联记录已不存在，请刷新后重试", 409)
        except Exception as exc:
            traceback.print_exc()
            return self.error_out(str(exc), 500)

    def do_PUT(self):
        path, params = self.route()
        try:
            if path == "/api/question":
                data = self.body_json()
                qid = self.to_int(data.get("id"))
                ok = core.update_question(qid, data)
                return self.json_out({"ok": ok}) if ok else self.error_out("题目不存在", 404)
            return self.error_out("接口不存在", 404)
        except (ValueError, RuntimeError) as exc:
            # 用户输入、配置或资源缺失类错误属于客户端可修正问题，不应当报 500
            return self.error_out(str(exc), 400)
        except sqlite3.IntegrityError:
            # AI 生成期间题目被删除等并发场景：关联记录已不存在，属于可重试的冲突
            return self.error_out("题目或关联记录已不存在，请刷新后重试", 409)
        except Exception as exc:
            traceback.print_exc()
            return self.error_out(str(exc), 500)

    def do_DELETE(self):
        path, params = self.route()
        try:
            if path == "/api/question":
                ok = core.delete_question(int(self.q(params, "id", "0")))
                return self.json_out({"ok": ok})
            if path == "/api/paper":
                ok = core.delete_paper(int(self.q(params, "id", "0")))
                return self.json_out({"ok": ok})
            if path == "/api/animation":
                ok = core.delete_animation(int(self.q(params, "qid", "0")))
                return self.json_out({"ok": ok})
            return self.error_out("接口不存在", 404)
        except (ValueError, RuntimeError) as exc:
            # 用户输入、配置或资源缺失类错误属于客户端可修正问题，不应当报 500
            return self.error_out(str(exc), 400)
        except sqlite3.IntegrityError:
            # AI 生成期间题目被删除等并发场景：关联记录已不存在，属于可重试的冲突
            return self.error_out("题目或关联记录已不存在，请刷新后重试", 409)
        except Exception as exc:
            traceback.print_exc()
            return self.error_out(str(exc), 500)


def _service_already_running() -> bool:
    """检测本程序的服务是否已在运行（避免重复启动造成端口冲突）。"""
    try:
        with urllib.request.urlopen(
            f"http://127.0.0.1:{PORT}/api/ping", timeout=2
        ) as resp:
            return json.loads(resp.read()).get("ok") is True
    except Exception:
        return False


def main():
    # 若服务已在运行，直接打开浏览器并退出，避免第二个进程抢占端口后静默失败
    if _service_already_running():
        webbrowser.open(f"http://127.0.0.1:{PORT}/")
        print("服务已在运行，已打开浏览器。")
        return
    core.init_db()
    server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    url = f"http://127.0.0.1:{PORT}/"
    print("=" * 58)
    print("  错题成长舱已启动")
    print("  打开浏览器访问：" + url)
    print("  数据目录：" + str(core.DATA))
    print("  关闭窗口或按 Ctrl+C 停止服务")
    print("=" * 58)
    if os.environ.get("CUO_TI_NO_BROWSER") != "1":
        try:
            webbrowser.open(url)
        except Exception:
            pass
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止。数据已保存在 data/ 目录。")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
