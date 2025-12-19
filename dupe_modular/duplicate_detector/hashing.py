import hashlib
from PIL import Image
import imagehash

def hash_file(path, block_size=65536):
    hasher = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(block_size), b""):
            hasher.update(block)
    return hasher.hexdigest()

def hash_image(path):
    try:
        img = Image.open(path)
        return str(imagehash.phash(img))
    except Exception:
        return None
