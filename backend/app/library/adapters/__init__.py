"""Source adapters by `library.source.adapter` key."""
import httpx

from .base import Adapter, NeedsUpload, make_client
from .csv_table import CsvAdapter
from .feed import FeedAdapter, FeedError
from .loinc import LoincAdapter
from .mesh import MeshAdapter
from .snomed import SnomedAdapter
from .who_icd import WhoIcdAdapter

ADAPTERS: dict[str, type[Adapter]] = {
    "feed": FeedAdapter, "loinc": LoincAdapter, "who_icd": WhoIcdAdapter, "mesh": MeshAdapter, "snomed": SnomedAdapter,
    "csv": CsvAdapter, "builtin": Adapter,
}


def get_adapter(source: dict, client: httpx.Client | None = None, current_version: str | None = None) -> Adapter:
    return ADAPTERS.get(source["adapter"], Adapter)(source, client=client, current_version=current_version)


__all__ = ["ADAPTERS", "Adapter", "FeedError", "NeedsUpload", "get_adapter", "make_client"]
