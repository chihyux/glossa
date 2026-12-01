import sys
from pathlib import Path
from urllib.parse import quote

from flask import Flask, Response, jsonify, request

# 直接用 python server/app.py 執行時，sys.path 只有 server/，補上 repo root
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import settings as settings_store
from server import analysis, grammar, quizlet, store, vocab
from server import wordlists as wordlists_store
from server.schemas import LEVELS

# 內建單字表以 repo 裡的檔案為準，要改就改檔
READ_ONLY = {"error": "內建單字表不能在這裡修改"}, 403

WEB_DIR = Path(__file__).resolve().parent.parent / "web"


def create_app(data_dir: Path | None = None,
               builtin_dir: Path | None = None) -> Flask:
    data_dir = data_dir or settings_store.DEFAULT_DATA_DIR
    app = Flask(__name__, static_folder=str(WEB_DIR), static_url_path="")

    def get_bundle(slug):
        return store.load_bundle(data_dir, slug)

    # 兩份不綁文章的題庫共用同一個 qid 空間，用 id 前綴分流
    def find_bankless(qid):
        if str(qid).startswith("v"):
            return "vocab", vocab.find(vocab.load_bank(data_dir), qid)
        return "grammar", grammar.find(grammar.load_bank(data_dir), qid)

    @app.get("/")
    def index():
        return app.send_static_file("index.html")

    @app.get("/api/articles")
    def articles():
        s = settings_store.load_settings(data_dir)
        exposed = {k: s[k] for k in ["current_level", "exam_style",
                                     "seconds_per_reading", "seconds_per_cloze",
                                     "seconds_per_grammar", "seconds_per_vocab",
                                     "graduate_correct_count"]}
        return jsonify({"articles": store.list_articles(data_dir),
                        "settings": exposed})

    @app.get("/api/articles/<slug>")
    def article(slug):
        bundle = get_bundle(slug)
        if bundle is None:
            return jsonify({"error": "文章不存在，或翻譯出題的資料不完整"}), 404
        return jsonify(bundle)

    @app.post("/api/attempts")
    def submit():
        payload = request.get_json(force=True)
        try:
            attempt = analysis.grade_attempt(payload, get_bundle, find_bankless)
        except (KeyError, TypeError) as exc:
            return jsonify({"error": f"交卷內容不合法: {exc}"}), 400
        store.append_result(data_dir, attempt)
        return jsonify({"attempt": attempt})

    @app.get("/api/analysis")
    def analysis_view():
        return jsonify(analysis.build_analysis(
            store.load_results(data_dir), settings_store.load_settings(data_dir), get_bundle))

    @app.get("/api/grammar")
    def grammar_bank():
        # 抽過的題目不再回傳：同一題重複練沒有練習價值，答錯的那些走錯題重練。
        # total 是整份題庫的題數，前端要用它說明剩幾題沒抽過。
        # favorites 是題目本體，收藏輪要練的就是這些（抽過也照樣給）
        bank = grammar.load_bank(data_dir)
        asked = analysis.asked_qids(store.load_results(data_dir), "grammar")
        return jsonify({"questions": [q for q in bank if q["id"] not in asked],
                        "total": len(bank),
                        "favorites": grammar.favorite_questions(data_dir)})

    @app.post("/api/favorites")
    def toggle_favorite():
        payload = request.get_json(force=True) or {}
        qid = payload.get("qid")
        if grammar.find(grammar.load_bank(data_dir), qid) is None:
            return jsonify({"error": "題目不存在"}), 404
        ids = grammar.toggle_favorite(data_dir, qid, bool(payload.get("on")))
        return jsonify({"favorites": ids})

    @app.get("/api/vocab")
    def vocab_bank():
        bank = vocab.load_bank(data_dir)
        asked = analysis.asked_qids(store.load_results(data_dir), "vocab")
        return jsonify({"questions": [q for q in bank if q["id"] not in asked],
                        "total": len(bank)})

    @app.get("/api/wrong-questions")
    def wrong_questions():
        settings = settings_store.load_settings(data_dir)
        keys = analysis.wrong_bank(store.load_results(data_dir),
                                   settings["graduate_correct_count"])
        questions = []
        for slug, qid in keys:
            if slug is None:  # 文法題與單字題不屬於任何文章，改從題庫找
                typ, q = find_bankless(qid)
                if q is not None:
                    # 重練頁把 article_title 當出處標籤印在題目後面。文法題沒有
                    # 出處文章，就印文法點；單字題只印題型，印出單字就是送答案
                    label = f"文法題：{q['point']}" if typ == "grammar" else "單字題"
                    questions.append({**q, "type": typ, "slug": None,
                                      "article_title": label})
                continue
            bundle = get_bundle(slug)
            if bundle is None:
                continue
            found = analysis.find_question(bundle["quiz"], qid)
            if found is None:
                continue
            typ, q = found
            # 閱讀題要對著原文才練得起來，而一輪重練是多篇文章混在一起，給不了
            # 原文，所以不收。閱讀題的錯題仍留在學習分析的錯題統計裡
            if typ == "reading":
                continue
            questions.append({**q, "type": typ, "slug": slug,
                              "article_title": bundle["meta"]["title"]})
        return jsonify({"questions": questions})

    @app.get("/api/report")
    def latest_report():
        reports = sorted((data_dir / "reports").glob("*.md")) \
            if (data_dir / "reports").exists() else []
        if not reports:
            return jsonify({"report": None})
        return jsonify({"report": reports[-1].read_text(encoding="utf-8"),
                        "name": reports[-1].name})

    @app.post("/api/level")
    def update_level():
        level = (request.get_json(force=True) or {}).get("level")
        if level not in LEVELS:
            return jsonify({"error": "等級不合法"}), 400
        settings = settings_store.load_settings(data_dir)
        settings["current_level"] = level
        settings_store.save_settings(data_dir, settings)
        return jsonify({"ok": True, "current_level": level})

    @app.get("/api/wordlists")
    def list_wordlists():
        return jsonify({"wordlists": wordlists_store.summaries(data_dir, builtin_dir)})

    @app.post("/api/wordlists")
    def create_wordlist():
        name = (request.get_json(force=True) or {}).get("name")
        try:
            return jsonify(wordlists_store.create_wordlist(data_dir, name, builtin_dir))
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

    @app.get("/api/wordlists/<wid>")
    def wordlist_detail(wid):
        wordlist = wordlists_store.get_wordlist(data_dir, wid, builtin_dir)
        if wordlist is None:
            return jsonify({"error": "單字表不存在"}), 404
        return jsonify(wordlist)

    @app.post("/api/wordlists/<wid>/items")
    def add_wordlist_items(wid):
        items = (request.get_json(force=True) or {}).get("items") or []
        try:
            return jsonify(wordlists_store.add_items(data_dir, wid, items, builtin_dir))
        except wordlists_store.ReadOnlyError:
            return READ_ONLY
        except KeyError:
            return jsonify({"error": "單字表不存在"}), 404

    @app.delete("/api/wordlists/<wid>/items/<word>")
    def delete_wordlist_item(wid, word):
        try:
            return jsonify({"count": wordlists_store.remove_item(data_dir, wid, word, builtin_dir)})
        except wordlists_store.ReadOnlyError:
            return READ_ONLY
        except KeyError:
            return jsonify({"error": "單字表或該單字不存在"}), 404

    @app.patch("/api/wordlists/<wid>")
    def rename_wordlist(wid):
        name = (request.get_json(force=True) or {}).get("name")
        try:
            return jsonify(wordlists_store.rename_wordlist(data_dir, wid, name, builtin_dir))
        except wordlists_store.ReadOnlyError:
            return READ_ONLY
        except KeyError:
            return jsonify({"error": "單字表不存在"}), 404
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

    @app.delete("/api/wordlists/<wid>")
    def delete_wordlist(wid):
        try:
            wordlists_store.delete_wordlist(data_dir, wid, builtin_dir)
        except wordlists_store.ReadOnlyError:
            return READ_ONLY
        except KeyError:
            return jsonify({"error": "單字表不存在"}), 404
        return jsonify({"ok": True})

    @app.post("/api/quizlet/parse")
    def parse_quizlet():
        # 只解析不寫檔：前端拿去出預覽，使用者確認後才走既有的 items 端點
        text = (request.get_json(force=True) or {}).get("text") or ""
        return jsonify({"items": quizlet.from_quizlet(text)})

    @app.get("/api/wordlists/<wid>/export")
    def export_wordlist(wid):
        wordlist = wordlists_store.get_wordlist(data_dir, wid, builtin_dir)
        if wordlist is None:
            return jsonify({"error": "單字表不存在"}), 404
        text = quizlet.to_quizlet(wordlist["items"],
                                  with_example=request.args.get("with_example") == "1")
        resp = Response(text, mimetype="text/plain")
        resp.headers["Content-Type"] = "text/plain; charset=utf-8"
        # 單字表名稱是中文，ASCII 檔名留給舊瀏覽器，filename* 給實際名稱。
        # 內建表的 id 取自中文檔名，也要 quote：標頭只能是 latin-1，否則 server 直接斷線
        encoded = quote("glossa-" + wordlist["name"] + ".txt")
        resp.headers["Content-Disposition"] = (
            f'attachment; filename="glossa-{quote(wid)}.txt"; '
            f"filename*=UTF-8''{encoded}")
        return resp

    return app


if __name__ == "__main__":
    create_app().run(host="127.0.0.1", port=8765, debug=True)
