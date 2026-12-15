"""Makes the gallery's thumbnails: one picture of each example, as the viewer draws it.

    1. start the app:  APP_PASSWORD=anything uvicorn --app-dir backend app.main:app --port 8000
       (with a password set, so the page is in showcase mode, as a visitor sees it)
    2. python scripts/build_showcase_thumbs.py [id ...]

It drives a headless Chrome over the DevTools protocol (no extra packages beyond
`websockets` and `Pillow`): opens each example through the page's own
`?example=<id>` link, hides everything but the 3D canvas, and saves a 480 x 300
WebP to frontend/showcase/thumbs/. The pictures are committed, so visitors and
the build never need a browser. Re-run after adding or changing an example.
"""

import base64
import io
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

import numpy as np
from PIL import Image
from websockets.sync.client import connect

ROOT = Path(__file__).resolve().parent.parent
INDEX = json.loads((ROOT / "frontend" / "showcase" / "index.json").read_text(encoding="utf-8"))
OUT = ROOT / "frontend" / "showcase" / "thumbs"
URL = os.environ.get("SHOWCASE_URL", "http://127.0.0.1:8000/")
BROWSER = os.environ.get("BROWSER_EXE", r"C:\Program Files\Google\Chrome\Application\chrome.exe")
PORT = 9334
WIDTH, HEIGHT = 1600, 1000
THUMB = (480, 300)
SCALE = 2  # render at twice the size, so a small part still crops sharp
MARGIN = 1.35  # the cropped part's size, as a multiple of the part

HIDE_EVERYTHING_BUT_THE_CANVAS = """(() => {
  const canvas = document.querySelector('canvas');
  if (!canvas) return false;
  for (let node = canvas; node && node !== document.body; node = node.parentElement) {
    for (const sibling of node.parentElement.children) {
      if (sibling !== node) sibling.style.visibility = 'hidden';
    }
  }
  const box = canvas.getBoundingClientRect();
  return [box.x, box.y, box.width, box.height];
})()"""


def crop_to_part(image: Image.Image) -> Image.Image:
    """The part, with a margin, as the largest 16:10 box that fits the picture.

    The part is the coloured pixels: the background and its grid are dark and grey."""
    pixels = np.asarray(image).astype(int)
    top, bottom = pixels.max(axis=2), pixels.min(axis=2)
    ys, xs = np.nonzero((top - bottom > 40) & (top > 80))
    height, width = pixels.shape[:2]
    if len(xs) < 50:  # nothing recognisable: the middle of the picture
        return image.crop((width // 6, height // 6, width - width // 6, height - height // 6))
    x0, x1, y0, y1 = xs.min(), xs.max(), ys.min(), ys.max()
    crop_w = max((x1 - x0) * MARGIN, (y1 - y0) * MARGIN * 1.6, 240)
    crop_w = min(crop_w, width, height * 1.6)
    crop_h = crop_w / 1.6
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    left = min(max(cx - crop_w / 2, 0), width - crop_w)
    top_edge = min(max(cy - crop_h / 2, 0), height - crop_h)
    return image.crop((round(left), round(top_edge), round(left + crop_w), round(top_edge + crop_h)))


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    profile = tempfile.mkdtemp(prefix="jokercad-thumbs-")
    proc = subprocess.Popen(
        [BROWSER, "--headless=new", f"--remote-debugging-port={PORT}", f"--user-data-dir={profile}",
         f"--window-size={WIDTH},{HEIGHT}", "--hide-scrollbars", "--use-gl=angle", "--use-angle=swiftshader",
         "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist", "--no-first-run", "about:blank"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    try:
        targets = []
        for _ in range(40):
            try:
                targets = json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json/list", timeout=2))
                if any(t["type"] == "page" for t in targets):
                    break
            except Exception:
                time.sleep(0.5)
        page = next(t for t in targets if t["type"] == "page")
        ws = connect(page["webSocketDebuggerUrl"], max_size=64 * 1024 * 1024)
        counter = [0]

        def send(method, **params):
            counter[0] += 1
            ws.send(json.dumps({"id": counter[0], "method": method, "params": params}))
            while True:
                msg = json.loads(ws.recv())
                if msg.get("id") == counter[0]:
                    if "error" in msg:
                        raise RuntimeError(f"{method}: {msg['error']}")
                    return msg.get("result", {})

        def js(expression):
            result = send("Runtime.evaluate", expression=expression, returnByValue=True, awaitPromise=True)
            if "exceptionDetails" in result:
                raise RuntimeError(str(result["exceptionDetails"]))
            return result["result"].get("value")

        send("Page.enable")
        send("Emulation.setDeviceMetricsOverride", width=WIDTH, height=HEIGHT, deviceScaleFactor=SCALE, mobile=False)

        wanted = sys.argv[1:]  # optionally just these ids
        for entry in INDEX:
            if wanted and entry['id'] not in wanted:
                continue
            # a fresh page each time, so one example's project doesn't leak into the next
            for attempt in (1, 2):  # a page occasionally loads before the engine is ready: try once more
                send("Page.navigate", url=f"{URL}?example={entry['id']}")
                time.sleep(2)
                opened = False
                for _ in range(40):
                    if js("document.body.innerText.includes('Ready-made example')"):
                        opened = True
                        break
                    time.sleep(1)
                if opened:
                    break
            else:
                print(f"{entry['id']}: the example never opened")
                return 1
            time.sleep(2.5)  # let the camera settle on the part
            box = js(HIDE_EVERYTHING_BUT_THE_CANVAS)
            if not box:
                print(f"{entry['id']}: no 3D canvas")
                return 1
            time.sleep(0.5)
            data = send("Page.captureScreenshot", format="png")["data"]
            image = Image.open(io.BytesIO(base64.b64decode(data))).convert("RGB")
            image = crop_to_part(image)
            image = image.resize(THUMB, Image.LANCZOS)
            path = OUT / f"{entry['id']}.webp"
            image.save(path, "WEBP", quality=82, method=6)
            print(f"{entry['id']:<16} {path.stat().st_size / 1024:5.1f} KB")
    finally:
        proc.terminate()
    return 0


if __name__ == "__main__":
    sys.exit(main())
