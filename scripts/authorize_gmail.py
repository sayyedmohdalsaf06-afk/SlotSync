"""Authorize a Gmail sender locally. Keep the output private."""
import base64
import hashlib
import json
import os
import secrets
import sys
import threading
import urllib.parse
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

if len(sys.argv) != 2:
    sys.exit("Usage: python3 authorize_gmail.py /path/to/client_secret.json")
client = json.loads(Path(sys.argv[1]).expanduser().read_text())["installed"]
state = secrets.token_urlsafe(32)
verifier = secrets.token_urlsafe(64)
challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
result = {}


class Callback(BaseHTTPRequestHandler):
    def do_GET(self):
        params = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
        if params.get("state", [""])[0] != state:
            self.send_error(400)
            return
        result.update({key: value[0] for key, value in params.items()})
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"You can close this window and return to Terminal.")

    def log_message(self, *args):
        pass


server = HTTPServer(("127.0.0.1", 0), Callback)
server.timeout = 180
redirect = f"http://127.0.0.1:{server.server_port}/"
params = {
    "client_id": client["client_id"],
    "redirect_uri": redirect,
    "response_type": "code",
    "scope": "https://www.googleapis.com/auth/gmail.send",
    "access_type": "offline",
    "prompt": "consent",
    "state": state,
    "code_challenge": challenge,
    "code_challenge_method": "S256",
}
url = "https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode(params)
print("Opening Google authorization in your browser.")
threading.Thread(target=webbrowser.open, args=(url,), daemon=True).start()
server.handle_request()
server.server_close()
if "code" not in result:
    sys.exit("Authorization did not complete. Check your test user and try again.")
body = urllib.parse.urlencode({
    "client_id": client["client_id"],
    "client_secret": client["client_secret"],
    "code": result["code"],
    "code_verifier": verifier,
    "redirect_uri": redirect,
    "grant_type": "authorization_code",
}).encode()
with urllib.request.urlopen("https://oauth2.googleapis.com/token", body, timeout=30) as response:
    token = json.load(response)
if not token.get("refresh_token"):
    sys.exit("Google did not return a refresh token. Try again.")
output = Path.home() / "Downloads" / "slotsync-gmail-private.txt"
fd = os.open(output, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
with os.fdopen(fd, "w") as f:
    f.write("GMAIL_CLIENT_ID=" + client["client_id"] + "\n")
    f.write("GMAIL_CLIENT_SECRET=" + client["client_secret"] + "\n")
    f.write("GMAIL_REFRESH_TOKEN=" + token["refresh_token"] + "\n")
print("Credentials saved privately to", output)
