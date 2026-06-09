from apps.realtime.application import app

__all__ = ["app"]


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5550, debug=True)
