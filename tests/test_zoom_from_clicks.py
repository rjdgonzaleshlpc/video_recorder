from zoom_plan import zooms_from_clicks


def test_nearby_clicks_share_one_zoom():
    ev = [{"t": 10, "x": 1000, "y": 500}, {"t": 12, "x": 1050, "y": 520}]
    assert zooms_from_clicks(ev, 1920, 1080, 60) == [{"start": 9.2, "end": 14.0, "zoom": 1.5, "cx": 1025, "cy": 510}]


def test_far_or_late_clicks_start_new_zooms_but_lone_clicks_get_none():
    ev = [{"t": 10, "x": 100, "y": 100}, {"t": 11, "x": 1800, "y": 900}, {"t": 12, "x": 1790, "y": 910}, {"t": 30, "x": 1800, "y": 900}]
    z = zooms_from_clicks(ev, 1920, 1080, 60)
    assert len(z) == 1 and z[0]["cx"] == 1795       # the lone clicks at 10 s and 30 s are left to the magnifier


def test_typing_extends_zoom_and_clamps_to_video():
    ev = [{"t": 0.3, "x": 500, "y": 400}, {"t": 1.0, "type_end": 58.9, "x": 500, "y": 400}]
    z = zooms_from_clicks(ev, 1920, 1080, 60)[0]
    assert z["start"] == 0 and z["end"] == 59.5
