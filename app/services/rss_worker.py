from PySide6.QtCore import QThread, Signal

from app.services.rss_collector import RSSCollector


class RSSCollectionThread(QThread):
    collection_finished = Signal(object)
    collection_failed = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)

    def run(self):
        try:
            result = RSSCollector().collect()
            self.collection_finished.emit(result)
        except Exception as error:
            self.collection_failed.emit(str(error))
