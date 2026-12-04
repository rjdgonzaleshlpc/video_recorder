import json
from clicklog import ClickLog, safe_name


def test_click_times_are_relative_and_rounded(tmp_path):
    log = ClickLog(tmp_path / "a.clicks.json", tmp_path / "shots"); log.set_origin(1000.0)
    assert log.click(1012.843, 10, 20, "left") == "0001.png"
    assert json.loads((tmp_path / "a.clicks.json").read_text())[0] == {"t": 12.84, "x": 10, "y": 20, "button": "left", "shot": "0001.png"}


def test_click_before_origin_is_dropped(tmp_path):
    log = ClickLog(tmp_path / "a.json", tmp_path / "s"); log.set_origin(1000.0)
    assert log.click(999.5, 1, 1, "left") is None


def test_events_before_origin_known_are_retimed(tmp_path):
    log = ClickLog(tmp_path / "a.json", tmp_path / "s"); log.click(1002.0, 1, 1, "left"); log.set_origin(1000.0)
    assert json.loads((tmp_path / "a.json").read_text())[0]["t"] == 2.0


def test_keys_merge_into_bursts_and_store_no_keys(tmp_path):
    log = ClickLog(tmp_path / "a.json", tmp_path / "s"); log.set_origin(0)
    for t in (5.0, 5.4, 6.8): log.key(t, 300, 200)
    log.key(9.0, 300, 200)
    ev = json.loads((tmp_path / "a.json").read_text())
    assert ev == [{"t": 5.0, "type_end": 6.8, "x": 300, "y": 200}, {"t": 9.0, "type_end": 9.0, "x": 300, "y": 200}]


def test_safe_name_never_overwrites(tmp_path):
    (tmp_path / "Refills.mp4").touch()
    assert safe_name(tmp_path, "Refills") == "Refills 2"
    assert safe_name(tmp_path, 'a/b:c?') == "abc"


def test_safe_name_treats_leftovers_of_a_failed_recording_as_taken(tmp_path):
    (tmp_path / "X.recording.mkv").touch()
    assert safe_name(tmp_path, "X") == "X 2"
    (tmp_path / "Y clicks").mkdir()
    assert safe_name(tmp_path, "Y") == "Y 2"
    (tmp_path / "Z.clicks.json").touch()
    assert safe_name(tmp_path, "Z") == "Z 2"
