import sys
from pathlib import Path

from flask import Flask, jsonify, request

# 直接用 python server/app.py 執行時，sys.path 只有 server/，補上 repo root
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import settings as settings_store
from server import analysis, store
from server.schemas import LEVELS

WEB_DIR = Path(__file__).resolve().parent.parent / "web"


def create_app(data_dir: Path | None = None) -> Flask:
    data_dir = data_dir or settings_store.DEFAULT_DATA_DIR
    app = Flask(__name__, static_folder=str(WEB_DIR), static_url_path="")

    def get_bundle(slug):
        return store.load_bundle(data_dir, slug)

    @app.get("/")
    def index():
        return app.send_static_file("index.html")

    @app.get("/api/articles")
    def articles():
        s = settings_store.load_settings(data_dir)
        exposed = {k: s[k] for k in ["current_level", "exam_style",
                                     "seconds_per_reading", "seconds_per_cloze",
                                     "hint_weight", "graduate_correct_count"]}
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
        settings = settings_store.load_settings(data_dir)
        payload["hint_weight"] = settings["hint_weight"]
        try:
            attempt = analysis.grade_attempt(payload, get_bundle)
        except (KeyError, TypeError) as exc:
            return jsonify({"error": f"交卷內容不合法: {exc}"}), 400
        store.append_result(data_dir, attempt)
        return jsonify({"attempt": attempt})

    @app.get("/api/analysis")
    def analysis_view():
        return jsonify(analysis.build_analysis(
            store.load_results(data_dir), settings_store.load_settings(data_dir), get_bundle))

    @app.get("/api/wrong-questions")
    def wrong_questions():
        settings = settings_store.load_settings(data_dir)
        keys = analysis.wrong_bank(store.load_results(data_dir),
                                   settings["graduate_correct_count"])
        questions = []
        for slug, qid in keys:
            bundle = get_bundle(slug)
            if bundle is None:
                continue
            found = analysis.find_question(bundle["quiz"], qid)
            if found is None:
                continue
            typ, q = found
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

    return app


if __name__ == "__main__":
    create_app().run(host="127.0.0.1", port=8765, debug=True)
