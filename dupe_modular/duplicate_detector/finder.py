import os
from collections import defaultdict
from duplicate_detector.hashing import hash_file, hash_image

IMAGE_EXT = (".jpg", ".jpeg", ".png", ".bmp", ".gif", ".tiff")

class DuplicateFinder:
    def __init__(self):
        self.by_name = defaultdict(list)
        self.by_hash = defaultdict(list)
        self.by_visual = defaultdict(list)

    def add_file(self, path):
        filename = os.path.basename(path)
        self.by_name[filename].append(path)

        try:
            file_hash = hash_file(path)
            self.by_hash[file_hash].append(path)
        except Exception:
            pass

        if path.lower().endswith(IMAGE_EXT):
            visual = hash_image(path)
            if visual:
                self.by_visual[visual].append(path)

    def get_duplicates(self):
        return {
            "nombre": [v for v in self.by_name.values() if len(v) > 1],
            "hash": [v for v in self.by_hash.values() if len(v) > 1],
            "visual": [v for v in self.by_visual.values() if len(v) > 1],
        }