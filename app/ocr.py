import re

import numpy as np
from rapidocr_onnxruntime import RapidOCR

PROGRESS_RE = re.compile(r"(\d+)\s*/\s*(\d+)")


class ProgressReader:
    """Reads `current/max` numbers from a cultivation bar image via RapidOCR."""

    def __init__(self):
        self.ocr = RapidOCR(use_cls=False)
        self.last_raw = ""

    @staticmethod
    def parse_progress(text):
        m = PROGRESS_RE.search(text or "")
        if not m:
            return None
        cur, mx = int(m.group(1)), int(m.group(2))
        # Reject garbage reads like a Chinese char misread as a leading digit (e.g. 34247/10000)
        if mx <= 0 or cur > mx * 1.1:
            return None
        return cur, mx

    @staticmethod
    def isolate_white_text(img_bgr):
        """Strip gold/brown bar fill so white text stays high-contrast even at 100% full."""
        b = img_bgr[:, :, 0].astype(np.int16)
        g = img_bgr[:, :, 1].astype(np.int16)
        r = img_bgr[:, :, 2].astype(np.int16)
        sat = np.maximum(np.maximum(r, g), b) - np.minimum(np.minimum(r, g), b)
        white = np.clip(b - sat, 0, 255).astype(np.uint8)
        return np.repeat(white[:, :, None], 3, axis=2)

    def _try_read(self, img_bgr):
        res, _ = self.ocr(img_bgr)
        texts = []
        for _, text, _ in (res or []):
            texts.append(text)
            parsed = self.parse_progress(text)
            if parsed:
                return parsed
        if texts:
            self.last_raw = " | ".join(texts)
        return None

    def read(self, img_bgr):
        self.last_raw = ""
        # Strip gold bar background first (critical when bar is 100% full), fall back to raw
        return self._try_read(self.isolate_white_text(img_bgr)) or self._try_read(img_bgr)
