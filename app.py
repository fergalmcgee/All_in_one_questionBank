from apps.question_bank.application import app

__all__ = ["app"]


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=9875, debug=True)
