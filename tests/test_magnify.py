from magnify import layout, drop_zooms_during, parse

PANEL = (149, 96, 1622, 880)          # PX, PY, PW, PH for a 1916x1024 recording... any panel works


def test_card_is_centred_on_the_field_and_enlarged():
    L = layout((948, 730, 210, 30), 2.0, 1916, 1024, PANEL)
    sx, sy = 1622 / 1916, 880 / 1024
    assert abs(L["X"] + L["W"] / 2 - (149 + (948 + 105) * sx)) <= 1
    assert abs(L["Y"] + L["H"] / 2 - (96 + (730 + 15) * sy)) <= 1
    assert L["cw"] == round(210 * sx * 2 / 2) * 2


def test_card_stays_inside_the_panel_and_never_gets_huge():
    L = layout((1850, 1000, 60, 20), 2.0, 1916, 1024, PANEL)      # bottom-right corner
    assert L["X"] + L["W"] <= 149 + 1622 and L["Y"] + L["H"] <= 96 + 880
    L = layout((0, 0, 1500, 40), 2.0, 1916, 1024, PANEL)          # very wide field: scale is limited
    assert L["W"] <= 0.8 * 1622 + 2 * 12 + 2


def test_zooms_overlapping_a_magnifier_are_dropped():
    zooms = [{"start": 1, "end": 4}, {"start": 10, "end": 14}, {"start": 20, "end": 25}]
    assert drop_zooms_during(zooms, [(12.0, 15.0)]) == [{"start": 1, "end": 4}, {"start": 20, "end": 25}]


def test_parse_magnify_line():
    assert parse(["@magnify", "17.5", "21", "948,730,210,30"]) == (17.5, 21.0, (948, 730, 210, 30), 2.0)
    assert parse(["@magnify", "1", "2", "1,2,3,4", "1.6"])[3] == 1.6
