from capture import list_mics, record_cmd, parse_video_start, finalize_cmd

SAMPLE = '[dshow @ 0] "Integrated Camera" (video)\n[dshow @ 0] "Headset Microphone (Jabra)" (audio)\n[dshow @ 0]   Alternative name "@device_cm_x"\n[dshow @ 0] "Microphone Array (Realtek)" (audio)\n'

LOG = """Input #0, gdigrab, from 'desktop':
  Duration: N/A, start: 1796408419.499629, bitrate: 3317770 kb/s
Input #1, dshow, from 'audio=Mic':
  Duration: N/A, start: 354170.636000, bitrate: 1411 kb/s
"""


def test_list_mics_only_audio():
    assert list_mics(SAMPLE) == ["Headset Microphone (Jabra)", "Microphone Array (Realtek)"]


def test_record_cmd_has_screen_and_mic(tmp_path):
    c = record_cmd("Headset Microphone (Jabra)", tmp_path / "x.mkv")
    assert "gdigrab" in c and "audio=Headset Microphone (Jabra)" in c and c[-1].endswith("x.mkv")
    assert "-copyts" not in c          # wall-clock pts corrupt the MKV; the origin comes from the log instead


def test_video_start_is_the_gdigrab_wallclock_not_the_mic_clock():
    assert parse_video_start(LOG) == 1796408419.499629
    assert parse_video_start("Input #1, dshow, from 'x':\n  Duration: N/A, start: 5.0") is None


def test_finalize_is_a_lossless_remux(tmp_path):
    c = finalize_cmd(tmp_path / "x.mkv", tmp_path / "x.mp4")
    assert ["-c", "copy"] == c[c.index("-c"):c.index("-c") + 2] and c[-1].endswith("x.mp4")


def test_commands_never_overwrite(tmp_path):
    from capture import finalize_cmd
    assert "-y" not in record_cmd("m", tmp_path / "x.mkv") and "-y" not in finalize_cmd(tmp_path / "x.mkv", tmp_path / "x.mp4")


def test_long_silences_are_reported_in_minutes_and_seconds():
    from capture import long_silences
    log = "[silencedetect @ 0] silence_start: 125.4\n[silencedetect @ 0] silence_end: 250.0 | silence_duration: 124.6\n[silencedetect @ 0] silence_start: 400.2\n"
    assert long_silences(log, 410.0) == [(125.4, 250.0), (400.2, 410.0)]   # an open silence runs to the end


def test_records_only_the_primary_screen(tmp_path):
    c = record_cmd("m", tmp_path / "x.mkv", (1920, 1080))
    i = c.index("gdigrab")
    assert c[c.index("-offset_x") + 1] == "0" and c[c.index("-offset_y") + 1] == "0" and c[c.index("-video_size") + 1] == "1920x1080"
    assert c.index("-video_size") < c.index("desktop")      # input options must come before -i
