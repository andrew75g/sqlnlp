from flask import Flask, jsonify, request

from sqlnlp.agent import Analyst

app = Flask(__name__)
analyst = Analyst()


@app.get("/healthz")
def healthz():
    return jsonify({"status": "ok"})


@app.post("/api/ask")
def ask():
    payload = request.get_json(silent=True) or {}
    question = payload.get("question")
    if not isinstance(question, str) or not question.strip():
        return jsonify({"error": "'question' must be a non-empty string"}), 400

    try:
        result = analyst.ask(question.strip())
    except Exception as exc:
        return jsonify({"error": f"Failed to answer question: {exc}"}), 500

    return jsonify(
        {
            "answer": result.answer,
            "sql": result.sql,
            "sql_result": result.sql_result,
            "chart_png_base64": result.chart_png_base64,
            "usage": result.usage,
        }
    )


if __name__ == "__main__":
    import os

    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
