import os
from dotenv import load_dotenv

load_dotenv()

# Viewport
VIEWPORT_WIDTH = int(os.getenv("VIEWPORT_WIDTH", 1920))
VIEWPORT_HEIGHT = int(os.getenv("VIEWPORT_HEIGHT", 1080))
# Scale factor 1 keeps memory low (1920x1080 ≈ 6 MB/image vs 25 MB at 2) while still
# rendering at ~320 DPI when placed ~6in wide in the report. 2 caused OOM with 19 images.
DEVICE_SCALE_FACTOR = int(os.getenv("DEVICE_SCALE_FACTOR", 1))

# Directories (relative to project root)
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUTPUT_DIR = os.path.join(BASE_DIR, os.getenv("OUTPUT_DIR", "output"))
SCREENSHOTS_DIR = os.path.join(BASE_DIR, os.getenv("SCREENSHOTS_DIR", "screenshots"))

# Playwright
HEADLESS = os.getenv("HEADLESS", "true").lower() == "true"
NSE_RATE_LIMIT_SECONDS = float(os.getenv("NSE_RATE_LIMIT_SECONDS", 2))

# Timeouts (ms)
PAGE_LOAD_TIMEOUT = int(os.getenv("PAGE_LOAD_TIMEOUT", 30000))
CHART_RENDER_TIMEOUT = int(os.getenv("CHART_RENDER_TIMEOUT", 3000))
ELEMENT_WAIT_TIMEOUT = int(os.getenv("ELEMENT_WAIT_TIMEOUT", 10000))

# Flask
FLASK_HOST = os.getenv("FLASK_HOST", "127.0.0.1")
FLASK_PORT = int(os.getenv("FLASK_PORT", 5000))
FLASK_DEBUG = os.getenv("FLASK_DEBUG", "false").lower() == "true"

# Logo
LOGO_PATH = os.path.join(BASE_DIR, "static", "images", "technossus_logo.png")
