import os
import threading
import queue

class FileScanner(threading.Thread):
    def __init__(self, root_folder, file_queue, progress_callback=None):
        super().__init__()
        self.root_folder = root_folder
        self.file_queue = file_queue
        self.progress_callback = progress_callback
        self._stop_event = threading.Event()

    def run(self):
        total = 0
        for root, _, files in os.walk(self.root_folder):
            if self._stop_event.is_set():
                break
            for file in files:
                full_path = os.path.join(root, file)
                self.file_queue.put(full_path)
                total += 1
                if self.progress_callback:
                    self.progress_callback(total)

    def stop(self):
        self._stop_event.set()
