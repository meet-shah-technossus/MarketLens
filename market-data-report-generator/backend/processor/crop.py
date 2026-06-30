"""
Phase 4 — Image Processing & Cropping Engine.

Responsibilities:
  - Trim uniform whitespace borders left over from clip captures
  - Standardize images for clean insertion into the Word document
  - Set DPI metadata so device_scale_factor=2 screenshots render at the right
    physical size in Word (a 2x image at 192 DPI = same physical size as 1x at 96 DPI)
  - Optimize PNG file size without visible quality loss

All screenshots are captured at DEVICE_SCALE_FACTOR=2, so a clip of W×H CSS px
produces a 2W×2H pixel image. We tag these as 192 DPI so python-docx sizes them
correctly when we request a width in inches.
"""
import os
from PIL import Image, ImageChops

from config.settings import DEVICE_SCALE_FACTOR, SCREENSHOTS_DIR

# Output DPI for the document. 96 CSS DPI × scale factor = effective DPI.
TARGET_DPI = 96 * DEVICE_SCALE_FACTOR  # 192 for scale factor 2

# Directory for processed images (separate from raw screenshots)
PROCESSED_DIR = os.path.join(os.path.dirname(SCREENSHOTS_DIR), "processed")


class ImageProcessor:
    """Crops, standardizes, and optimizes captured screenshots for the document."""

    def __init__(self, output_dir: str = None):
        self.output_dir = output_dir or PROCESSED_DIR
        os.makedirs(self.output_dir, exist_ok=True)

    # ------------------------------------------------------------------ #
    #  Whitespace trimming                                                #
    # ------------------------------------------------------------------ #

    @staticmethod
    def _trim_borders(img: Image.Image, bg_tolerance: int = 12) -> Image.Image:
        """
        Trim uniform (near-white) borders around the content.
        Uses the corner pixel as the assumed background color.
        bg_tolerance: how far a pixel can differ from bg and still count as border.
        """
        rgb = img.convert("RGB")
        bg_color = rgb.getpixel((0, 0))  # top-left corner = assumed background
        bg = Image.new("RGB", rgb.size, bg_color)
        diff = ImageChops.difference(rgb, bg)
        # Amplify small differences so the tolerance threshold works
        diff = ImageChops.add(diff, diff, 2.0, -bg_tolerance)
        bbox = diff.getbbox()
        if bbox:
            return img.crop(bbox)
        return img  # nothing to trim (image is all one color, or no border)

    # ------------------------------------------------------------------ #
    #  Padding                                                            #
    # ------------------------------------------------------------------ #

    @staticmethod
    def _add_padding(img: Image.Image, pad: int = 8,
                     color=(255, 255, 255)) -> Image.Image:
        """Add a uniform border of `pad` px around the image (in image pixels)."""
        w, h = img.size
        canvas = Image.new("RGB", (w + 2 * pad, h + 2 * pad), color)
        canvas.paste(img.convert("RGB"), (pad, pad))
        return canvas

    # ------------------------------------------------------------------ #
    #  Main per-image processing                                          #
    # ------------------------------------------------------------------ #

    def process(self, src_path: str, shot_id: str,
                trim: bool = True, pad: int = 8) -> str | None:
        """
        Process a single screenshot:
          1. Open and validate
          2. Optionally trim whitespace borders
          3. Add a small uniform padding
          4. Save as optimized PNG with correct DPI
        Returns the processed file path, or None if the source is invalid/missing.
        """
        if not os.path.exists(src_path):
            print(f"[WARN] Source missing for {shot_id}: {src_path}")
            return None

        try:
            img = Image.open(src_path)
            img.load()
        except Exception as e:
            print(f"[WARN] Could not open {shot_id}: {e!s:.60}")
            return None

        # Skip suspiciously tiny images (likely failed/blank captures)
        w, h = img.size
        if w < 50 or h < 50:
            print(f"[WARN] {shot_id} too small ({w}x{h}) — skipping as invalid")
            return None

        if trim:
            try:
                img = self._trim_borders(img)
            except Exception as e:
                print(f"[INFO] Trim skipped for {shot_id}: {e!s:.40}")

        if pad > 0:
            img = self._add_padding(img, pad=pad)

        out_path = os.path.join(self.output_dir, f"{shot_id}.png")
        img.save(out_path, format="PNG", optimize=True, dpi=(TARGET_DPI, TARGET_DPI))
        print(f"[OK] Processed {shot_id}: {w}x{h} -> {img.size[0]}x{img.size[1]} ({out_path})")
        return out_path

    def process_all(self, screenshot_map: dict, **kwargs) -> dict:
        """
        Process a dict of {shot_id: src_path}.
        Returns {shot_id: processed_path} (skips entries that fail).
        """
        results = {}
        for shot_id, src_path in screenshot_map.items():
            if src_path is None:
                print(f"[INFO] {shot_id} has no capture — skipping processing")
                results[shot_id] = None
                continue
            results[shot_id] = self.process(src_path, shot_id, **kwargs)
        return results


def _test():
    """Process all PNGs currently in the screenshots dir."""
    proc = ImageProcessor()
    screenshot_map = {}
    for fn in os.listdir(SCREENSHOTS_DIR):
        if fn.endswith(".png") and not fn.startswith("_"):
            shot_id = fn[:-4]
            screenshot_map[shot_id] = os.path.join(SCREENSHOTS_DIR, fn)
    results = proc.process_all(screenshot_map)
    ok = sum(1 for v in results.values() if v)
    print(f"\nProcessed {ok}/{len(results)} images into {proc.output_dir}")


if __name__ == "__main__":
    import sys
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    _test()
