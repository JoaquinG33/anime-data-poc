"""The default service, the repair of its text, the road without SPARQL and the kept baseline."""

from urllib.parse import parse_qs

import httpx
import pytest

from anime_poc.http_client import FetchError, HttpClient
from anime_poc.models import Attribute, SourceRecord
from anime_poc.providers import PROVIDERS
from anime_poc.providers.wikidata import WikidataProvider
from anime_poc.store import SourceStore

E, P = "http://www.wikidata.org/entity/", "http://www.wikidata.org/prop/direct/"
TITLE = "作品𠮷"


def entity(qid, title=TITLE):
    claim = {"rank": "normal", "mainsnak": {"snaktype": "value", "datavalue": {"value": {"id": "Q63952888"}}}}
    return {"id": qid, "labels": {"ja": {"language": "ja", "value": title}}, "aliases": {}, "claims": {"P31": [claim]}}


def service(sparql_works=True, seen=None):
    """Both query services damage the text here, so that only the right road gives the real title."""
    def handler(request):
        if seen is not None:
            seen.append(request.url.host)
        if request.url.host == "www.wikidata.org":
            q = parse_qs(request.url.query.decode())
            if q["action"] == ["wbgetentities"]:
                return httpx.Response(200, json={"entities": {i: entity(i) for i in q["ids"][0].split("|")}})
            hits = [{"title": "Q1"}] if q["srsearch"] == ["haswbstatement:P31=Q63952888"] else []
            return httpx.Response(200, json={"query": {"searchinfo": {"totalhits": len(hits)}, "search": hits}})
        if not sparql_works:
            return httpx.Response(503)
        query = parse_qs(request.content.decode())["query"][0]
        rows = []
        if "SELECT DISTINCT" in query and "P495" not in query:
            rows = [{"i": {"value": E + "Q1"}, "v": {"value": E + "Q63952888"}}]
        elif "skos:altLabel" in query:
            rows = [{"i": {"value": E + "Q1"}, "p": {"value": "http://www.w3.org/2000/01/rdf-schema#label"},
                     "v": {"value": "作品\ufffd\ufffd", "xml:lang": "ja"}}]
        return httpx.Response(200, json={"results": {"bindings": rows}})
    return handler


def read(tmp_path, provider, **kw):
    http = HttpClient(tmp_path, min_interval=0, transport=httpx.MockTransport(service(**kw)), sleep=lambda s: None)
    return {r.source_id: r for r in provider.fetch(http, tmp_path)}


def test_the_new_service_is_the_default_and_its_text_arrives_repaired(tmp_path):
    seen = []
    records = read(tmp_path, PROVIDERS["wikidata"], seen=seen)
    assert seen[0] == "query-next.wikidata.org" and "query.wikidata.org" not in seen
    assert records["Q1"].values("title_ja") == [TITLE]


def test_raw_reading_shows_the_damage_and_the_old_service_is_still_available(tmp_path):
    assert read(tmp_path, WikidataProvider("v2", raw=True))["Q1"].values("title_ja") == ["作品\ufffd\ufffd"]
    seen = []
    records = read(tmp_path / "old", WikidataProvider("v1"), seen=seen)
    assert set(seen) == {"query.wikidata.org"} and records["Q1"].dataset_version == "live-wdqs"


def test_without_sparql_the_entity_api_gives_the_records_and_says_so(tmp_path, capsys):
    record = read(tmp_path, WikidataProvider(), sparql_works=False)["Q1"]
    assert record.values("title_ja") == [TITLE] and record.dataset_version == "live-entity-api"
    assert "entity API" in capsys.readouterr().err


@pytest.mark.parametrize("provider", [WikidataProvider("v1"), WikidataProvider("v2", raw=True)])
def test_measurements_never_fall_back_in_silence(tmp_path, provider):
    with pytest.raises(FetchError):
        read(tmp_path, provider, sparql_works=False)


def test_unknown_service_is_rejected():
    with pytest.raises(ValueError, match="unknown"):
        WikidataProvider("v3")


def test_a_new_ingest_keeps_a_copy_of_the_published_baseline(tmp_path):
    def record(title):
        return SourceRecord("wikidata", "Q1", "work", "tv", "u", "v", "now",
                            [Attribute("title_ja", title, source_field="t", license_id="x")])

    store = SourceStore(tmp_path, "wikidata")
    assert store.archive() is None
    store.replace_all([record("旧")])
    copy = store.archive()
    store.replace_all([record("新")])
    assert store.archive() != copy and len(list(copy.parent.iterdir())) == 2
    kept = SourceStore(tmp_path / "old", "wikidata")
    kept.path.parent.mkdir()
    kept.path.write_bytes(copy.read_bytes())
    assert kept.load()["Q1"].values("title_ja") == ["旧"]
