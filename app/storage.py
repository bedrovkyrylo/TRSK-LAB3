class InMemoryStore:

    def __init__(self):
        self._items = {}
        self._next_id = 1

    def create(self, data):
        item = {"id": self._next_id, **data}
        self._items[self._next_id] = item
        self._next_id += 1
        return item

    def get(self, item_id):
        return self._items.get(item_id)

    def all(self):
        return list(self._items.values())

    def delete(self, item_id):
        return self._items.pop(item_id, None) is not None

users = InMemoryStore()
categories = InMemoryStore()
records = InMemoryStore()
