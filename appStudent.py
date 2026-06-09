from apps.student_practice.application import app

__all__ = ["app"]


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=9100, debug=True)
