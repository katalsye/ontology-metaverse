"""Small Firestore/Storage boundary doubles, not an emulator.

Only the operations used by run_inference are implemented. Unknown operations
fail instead of silently returning MagicMocks. No credentials or network.
"""
from copy import deepcopy


class MemoryStore:
    def __init__(self):
        self.documents = {}
        self.bucket = Bucket()

    def collection(self, name):
        return Collection(self, name)

    def transaction(self):
        return LocalTransaction()


class LocalTransaction:
    """Sequential transaction boundary only; no conflict/retry emulation."""

    def set(self, ref, value, merge=False):
        ref.set(value, merge=merge)


class Collection:
    def __init__(self, store, path):
        self.store, self.path = store, path

    def document(self, name):
        return Document(self.store, f"{self.path}/{name}")

    def stream(self):
        prefix = self.path + "/"
        return [Snapshot(Document(self.store, key))
                for key in sorted(self.store.documents)
                if key.startswith(prefix) and "/" not in key[len(prefix):]]


class Document:
    def __init__(self, store, path):
        self.store, self.path = store, path

    def collection(self, name):
        return Collection(self.store, f"{self.path}/{name}")

    def get(self, transaction=None):
        return Snapshot(self)

    def set(self, value, merge=False):
        # Current engine writes top-level fields; arrays replace, not append.
        current = deepcopy(self.store.documents.get(self.path, {})) if merge else {}
        current.update(deepcopy(value))
        self.store.documents[self.path] = current

    def delete(self):
        self.store.documents.pop(self.path, None)


class Snapshot:
    def __init__(self, document):
        self.reference = document

    def to_dict(self):
        return deepcopy(self.reference.store.documents.get(self.reference.path))


class Bucket:
    def __init__(self):
        self.data = {}

    def blob(self, name):
        return Blob(self, name)

    def list_blobs(self, prefix):
        return [Blob(self, name) for name in sorted(self.data) if name.startswith(prefix)]


class Blob:
    def __init__(self, bucket, name):
        self.bucket, self.name = bucket, name

    def exists(self):
        return self.name in self.bucket.data

    def download_as_bytes(self):
        return self.bucket.data[self.name]

    def upload_from_file(self, file, content_type):
        self.bucket.data[self.name] = file.read()

    def delete(self):
        self.bucket.data.pop(self.name, None)
