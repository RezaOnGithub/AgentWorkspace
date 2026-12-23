#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""AnkiConnect round trip: create deck -> add note -> query it back -> delete the deck.
Run: uv run roundtrip.py   (stdlib only; Anki must be running — see start.sh)"""
import json, urllib.request

def ac(action, **params):
    req = urllib.request.Request("http://127.0.0.1:8765",
        json.dumps({"action": action, "version": 6, "params": params}).encode())
    r = json.load(urllib.request.urlopen(req, timeout=10))
    if r["error"]: raise SystemExit(f"{action} failed: {r['error']}")
    return r["result"]

assert ac("version") == 6
print("decks before:", ac("deckNames"))
ac("createDeck", deck="AC-Test")
try:
    nid = ac("addNote", note={"deckName": "AC-Test", "modelName": "Basic",
                              "fields": {"Front": "ping", "Back": "pong"}, "tags": ["ankiconnect-test"]})
    info = ac("notesInfo", notes=[nid])[0]
    assert {k: v["value"] for k, v in info["fields"].items()} == {"Front": "ping", "Back": "pong"}
    assert ac("findNotes", query="deck:AC-Test") == [nid]
    print("round trip OK: note", nid, info["tags"])
finally:
    ac("deleteDecks", decks=["AC-Test"], cardsToo=True)
print("decks after: ", ac("deckNames"))
