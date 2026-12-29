"""Command line and localhost interface for the same Python checker."""
import argparse
import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from checker import check

ROOT = Path(__file__).resolve().parent
EXAMPLES = json.loads((ROOT / "examples.json").read_text(encoding="utf-8"))
ASSETS = {"/": ("index.html", "text/html"), "/style.css": ("style.css", "text/css"),
          "/app.js": ("app.js", "text/javascript")}


class Handler(BaseHTTPRequestHandler):
    def respond(self, body, mime="application/json", status=200):
        if not isinstance(body, bytes):
            body = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/examples":
            self.respond({"examples": EXAMPLES, "semantic": self.server.paraphrase is not None})
        elif self.path in ASSETS:
            name, mime = ASSETS[self.path]
            self.respond((ROOT / name).read_bytes(), mime)
        else:
            self.send_error(404)

    def do_POST(self):
        if self.path != "/check":
            return self.send_error(404)
        if self.headers.get_content_type() != "application/json":
            return self.send_error(415)
        try:
            size = int(self.headers.get("Content-Length", 0))
            if not 0 < size <= 100_000:
                raise ValueError("Enter less than 100 KB of text.")
            data = json.loads(self.rfile.read(size))
            fields = ("reference", "answer", "required")
            if not isinstance(data, dict) or not all(isinstance(data.get(k, ""), str) for k in fields):
                raise ValueError("Use plain text for each field.")
            self.respond(check(*(data.get(k, "") for k in fields), paraphrase=self.server.paraphrase))
        except ValueError as exc:
            self.respond({"error": str(exc)}, status=400)


def serve(port, paraphrase):
    with ThreadingHTTPServer(("127.0.0.1", port), Handler) as server:
        server.paraphrase = paraphrase
        print(f"Open http://127.0.0.1:{server.server_port}/  (Ctrl+C to stop)", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


def show(report):
    for i, result in enumerate(report["results"], 1):
        print(f"{i}. [{result['verdict'].upper()}] {result['claim']}")
        for passage in result["evidence"]:
            print("   Policy:", passage)
        print("  ", result["reason"])
    for fact in report["missing"]:
        print("Missing required fact:", fact)
    for fact in report["unverified"]:
        print("Cannot verify requirement against policy:", fact)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="*", type=Path, metavar="FILE", help="policy.txt answer.txt")
    parser.add_argument("--example", choices=EXAMPLES)
    parser.add_argument("--required", type=Path, help="one required fact per line")
    parser.add_argument("--json", action="store_true", help="print JSON")
    parser.add_argument("--web", action="store_true", help="serve the local browser interface")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--semantic", action="store_true", help="also use the optional local model")
    args = parser.parse_args()
    if args.web and (args.files or args.example or args.required or args.json):
        parser.error("--web accepts only --port and --semantic")
    if args.files and (len(args.files) != 2 or args.example):
        parser.error("supply both policy.txt and answer.txt, or choose one example")
    try:
        paraphrase = None
        if args.semantic:
            from semantic import Paraphrases
            paraphrase = Paraphrases()
        if args.web:
            return serve(args.port, paraphrase)
        if args.files:
            reference, answer = (path.read_text(encoding="utf-8-sig") for path in args.files)
            sample = {"reference": reference, "answer": answer}
        else:
            sample = EXAMPLES[args.example or "mixed"].copy()
        if args.required:
            sample["required"] = args.required.read_text(encoding="utf-8-sig")
        report = check(**sample, paraphrase=paraphrase)
        if args.json:
            print(json.dumps(report, indent=2))
        else:
            show(report)
    except (ValueError, OSError, ImportError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    if sys.stdout.encoding.lower() != "utf-8":
        sys.stdout.reconfigure(encoding="utf-8")
    main()
