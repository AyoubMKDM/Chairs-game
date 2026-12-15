import http.server
import json
import os
import socketserver
import sys
import threading
import urllib.parse
import webbrowser

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ASSETS_DIR = os.path.join(BASE_DIR, "game_assets")
MANIFEST_JS_PATH = os.path.join(BASE_DIR, "assets_manifest.js")
VALID_IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp", ".svg", ".avif"}


def clean_answer_name(filename: str) -> str:
    stem, _ = os.path.splitext(filename)
    return stem.replace("_", " ").replace("-", " ").strip()


def scan_game_assets() -> dict:
    folders = {}
    total_images = 0
    populated_folders = 0

    if os.path.isdir(ASSETS_DIR):
        for entry in sorted(os.scandir(ASSETS_DIR), key=lambda e: e.name.lower()):
            if not entry.is_dir():
                continue
            items = []
            for file_entry in sorted(os.scandir(entry.path), key=lambda e: e.name.lower()):
                if not file_entry.is_file():
                    continue
                _, ext = os.path.splitext(file_entry.name)
                if ext.lower() not in VALID_IMAGE_EXTS:
                    continue
                rel_url = "game_assets/{}/{}".format(
                    urllib.parse.quote(entry.name),
                    urllib.parse.quote(file_entry.name),
                )
                items.append(
                    {
                        "name": clean_answer_name(file_entry.name),
                        "file": file_entry.name,
                        "url": rel_url,
                    }
                )
            folders[entry.name] = items
            if items:
                populated_folders += 1
                total_images += len(items)

    return {
        "baseDir": "game_assets",
        "folders": folders,
        "totalFolders": len(folders),
        "populatedFolders": populated_folders,
        "totalImages": total_images,
    }


def write_manifest_js(payload: dict) -> None:
    content = (
        "// Auto-generated from game_assets/ by server.py for offline file:// fallback.\n"
        "window.PRELOADED_GAME_ASSETS = "
        + json.dumps(payload, ensure_ascii=False, indent=2)
        + ";\n"
    )
    with open(MANIFEST_JS_PATH, "w", encoding="utf-8") as f:
        f.write(content)


class ChairsRequestHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=BASE_DIR, **kwargs)

    def end_headers(self):
        self.send_header("Cache-Control", "no-store, no-cache, must-revalidate, max-age=0")
        super().end_headers()

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/api/assets":
            payload = scan_game_assets()
            try:
                write_manifest_js(payload)
            except OSError:
                pass
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        if parsed.path == "/":
            self.path = "/the_chairs_lecture_hall_edition.html"

        super().do_GET()

    def log_message(self, format, *args):
        # Keep console output clean during live events
        pass


class ThreadingHTTPServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


def find_free_port(start_port: int = 8000, max_tries: int = 20) -> int:
    for port in range(start_port, start_port + max_tries):
        try:
            srv = ThreadingHTTPServer(("127.0.0.1", port), ChairsRequestHandler)
            srv.server_close()
            return port
        except OSError:
            continue
    return start_port


def main():
    payload = scan_game_assets()
    write_manifest_js(payload)

    if "--manifest-only" in sys.argv:
        print(
            f"Generated assets_manifest.js: {payload['populatedFolders']}/{payload['totalFolders']} folders, "
            f"{payload['totalImages']} images."
        )
        return

    port = find_free_port(8000)
    server = ThreadingHTTPServer(("127.0.0.1", port), ChairsRequestHandler)
    url = f"http://127.0.0.1:{port}/the_chairs_lecture_hall_edition.html"

    print("============================================================")
    print("  THE CHAIRS — Scientific Club Edition (Local Server)")
    print("============================================================")
    print(f"  Assets scanned : {payload['populatedFolders']}/{payload['totalFolders']} folders ({payload['totalImages']} images)")
    print(f"  Open in browser: {url}")
    print("  Keep this window open while running the game. Press Ctrl+C to stop.")
    print("============================================================")

    if "--no-open" not in sys.argv:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down server...")
        server.shutdown()


if __name__ == "__main__":
    main()
