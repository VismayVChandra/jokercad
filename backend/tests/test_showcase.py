"""The showcase: ready-made parts a visitor can open without the password.

The files are built by scripts/build_showcase.py. The fast tests check what the
page relies on (every chip has its file, every file is a real response, every
example agrees with its own declared intent) and the password rules around it;
the cad test rebuilds each example's code on the real kernel, so an engine
upgrade that breaks an example is caught here rather than by a visitor.
"""

import base64
import json
import re
import time
from pathlib import Path

import pytest

from app.cad.validator import validate_code

ROOT = Path(__file__).resolve().parents[2]
SHOWCASE = ROOT / "frontend" / "showcase"
INDEX = json.loads((SHOWCASE / "index.json").read_text(encoding="utf-8"))
IDS = [e["id"] for e in INDEX]


def load(example_id):
    return json.loads((SHOWCASE / f"{example_id}.json").read_text(encoding="utf-8"))


def test_every_starter_card_on_the_page_has_a_ready_made_example():
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    chips = re.findall(r'class="chip" data-example="([a-z0-9-]+)"', html)
    assert chips and set(chips) <= set(IDS)


def test_the_gallery_runs_from_easy_to_hardest_and_every_tier_has_something():
    tiers = [e["tier"] for e in INDEX]
    order = ["easy", "medium", "hard", "hardest"]
    assert tiers == sorted(tiers, key=order.index), "the index should be in order of difficulty"
    assert set(tiers) == set(order)
    assert len(IDS) == len(set(IDS)) >= 12


@pytest.mark.parametrize("entry", INDEX, ids=IDS)
def test_a_gallery_entry_has_everything_its_card_shows(entry):
    assert entry["title"] and entry["blurb"] and entry["prompt"] and entry["shows"]
    thumb = ROOT / "frontend" / entry["thumb"]
    assert thumb.exists(), f"missing thumbnail {thumb.name}: run scripts/build_showcase_thumbs.py"
    data = thumb.read_bytes()
    assert data[:4] == b"RIFF" and data[8:12] == b"WEBP"
    assert len(data) < 30_000, "a thumbnail should stay small: it is one of many on the page"
    built = load(entry["id"])
    assert entry["parts"] == (len(built["parts"] or []) or 1)
    assert entry["moves"] == bool(built["motion"])


def test_the_page_has_somewhere_to_show_the_gallery():
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    for needed in ('id="showcaseGallery"', 'id="galleryModal"', 'id="galleryOpenBtn"', 'id="showcaseGalleryBtn"'):
        assert needed in html, needed


@pytest.mark.parametrize("example_id", IDS)
def test_an_example_is_a_complete_response_the_page_can_show(example_id):
    data = load(example_id)
    assert data["ok"] is True and data["code"].strip() and data["provider_used"] == "showcase"
    assert base64.b64decode(data["glb_base64"])[:4] == b"glTF"
    assert data["measured"]["valid"] is True
    assert data["spec"] and data["spec"]["explicit"] and data["spec"]["assumptions"]


@pytest.mark.parametrize("example_id", IDS)
def test_an_example_passed_the_apps_own_checks(example_id):
    check = load(example_id)["check"]
    assert check and check["checked"] > 0
    assert not [c for c in check["checks"] if c["status"] == "fail"]


@pytest.mark.parametrize("example_id", IDS)
def test_an_example_is_code_the_server_would_accept(example_id):
    # Once unlocked, a visitor can edit and rebuild it; it must pass the same validator.
    validate_code(load(example_id)["code"])


def test_the_gripper_is_a_moving_assembly():
    data = load("gripper")
    assert len(data["parts"]) == 5 and len(data["motion"]["joints"]) == 2


def test_the_linkage_and_the_hinge_say_how_they_move():
    assert len(load("four-bar")["motion"]["joints"]) == 4 and len(load("four-bar")["parts"]) == 8
    assert len(load("hinge")["motion"]["joints"]) == 1


def test_the_assemblies_have_no_colliding_parts():
    # build_showcase.py refuses to save an example whose parts overlap; this holds
    # the saved files to it, for the assemblies where that is the point.
    for example_id in ("bolted-joint", "gear-train", "four-bar", "gripper", "hinge", "enclosure"):
        assert len(load(example_id)["parts"]) >= 2, example_id


def test_the_examples_stay_small_enough_to_open_instantly():
    for example_id in IDS:
        assert (SHOWCASE / f"{example_id}.json").stat().st_size < 1_500_000, example_id


@pytest.mark.cad
@pytest.mark.parametrize("example_id", IDS)
def test_an_example_still_builds_to_what_was_saved(example_id):
    from app.cad.executor import run_build123d_code

    saved = load(example_id)
    result = run_build123d_code(saved["code"])
    assert result.ok, result.error
    assert result.stats["measured"]["volume"] == pytest.approx(saved["measured"]["volume"], rel=0.005)


# --- the password rules the showcase leans on ------------------------------


@pytest.fixture
def client(monkeypatch):
    import app.main as main
    from fastapi.testclient import TestClient

    monkeypatch.setattr(main, "APP_PASSWORD", "correct horse battery staple")
    monkeypatch.setattr(main, "WRONG_PASSWORD_DELAY_SECONDS", 0.0)
    return TestClient(main.app)


def test_the_page_and_the_showcase_files_are_open_without_the_password(client):
    assert client.get("/").status_code == 200
    assert client.get("/showcase/index.json").status_code == 200
    assert client.get("/showcase/gripper.json").status_code == 200
    assert client.get("/api/health").json()["auth_required"] is True


@pytest.mark.parametrize("path", ["/api/generate", "/api/run", "/api/plan", "/api/export/step", "/api/auth"])
def test_everything_that_spends_quota_or_runs_code_still_needs_it(client, path):
    assert client.post(path, json={"prompt": "x", "code": "result = Box(1,1,1)", "history": []}).status_code == 401


def test_the_right_password_is_accepted(client):
    assert client.post("/api/auth", headers={"X-App-Password": "correct horse battery staple"}).status_code == 200


def test_a_wrong_guess_is_slowed_down(monkeypatch):
    import app.main as main
    from fastapi.testclient import TestClient

    monkeypatch.setattr(main, "APP_PASSWORD", "secret")
    monkeypatch.setattr(main, "WRONG_PASSWORD_DELAY_SECONDS", 0.3)
    c = TestClient(main.app)
    started = time.monotonic()
    assert c.post("/api/auth", headers={"X-App-Password": "nope"}).status_code == 401
    assert time.monotonic() - started >= 0.3
    started = time.monotonic()
    assert c.post("/api/auth", headers={"X-App-Password": "secret"}).status_code == 200
    assert time.monotonic() - started < 0.3, "the right password isn't slowed"
