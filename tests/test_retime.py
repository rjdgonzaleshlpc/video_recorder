from retime import speed_map, remap, setpts_expr

ACTIVE = lambda n: [True] * n          # activity samples, one per 0.2 s


def test_voice_longer_than_action_slows_video_but_not_below_0_6():
    # one line at 0 s needing 5 s (+0.25 gap) of voice, next line at 4 s; 10 s video, always active
    m = speed_map([(0.0, 5.0), (4.0, 1.0)], ACTIVE(50), 10.0)
    assert m[0] == (0.0, 4.0, 0.76)                     # 4 / 5.25 = 0.76
    m = speed_map([(0.0, 9.0), (4.0, 1.0)], ACTIVE(50), 10.0)
    assert m[0] == (0.0, 4.0, 0.6)                      # floor


def test_quiet_tail_keeps_a_short_pause_then_speeds_up():
    m = speed_map([(0.0, 1.75), (10.0, 0.5)], ACTIVE(55), 11.0)
    # voice + gap = 2.0 s at 1x, 0.6 s pause at 1x, the rest of the line's slot at 2x (screen is moving)
    assert m[:3] == [(0.0, 2.6, 1.0), (2.6, 10.0, 2.0), (10.0, 11.0, 1.0)]


def test_still_screen_runs_at_4x_and_very_long_ones_are_cut_in_the_middle():
    act = [True] * 15 + [False] * 35 + [True] * 50      # still from 3 s to 10 s
    m = speed_map([(0.0, 1.75), (10.0, 1.0)], act, 20.0)
    assert (3.0, 10.0, 4.0) in m
    act = [True] * 15 + [False] * 135 + [True] * 50     # still from 3 s to 30 s (27 s: 6.75 s even at 4x)
    m = speed_map([(0.0, 1.75), (30.0, 1.0)], act, 40.0)
    assert (3.0, 9.0, 4.0) in m and (9.0, 24.0, 0) in m and (24.0, 30.0, 4.0) in m   # 0 = cut


def test_remap_follows_speeds_and_cuts():
    m = [(0.0, 2.0, 1.0), (2.0, 6.0, 2.0), (6.0, 10.0, 0), (10.0, 12.0, 0.5)]
    assert remap(m, 1.0) == 1.0
    assert remap(m, 4.0) == 3.0          # 2 + 2/2
    assert remap(m, 8.0) == 4.0          # inside the cut: lands at the cut point
    assert remap(m, 11.0) == 6.0         # 4 + 1/0.5
    assert remap(m, 12.0) == 8.0


def test_setpts_is_a_flat_sum_without_cut_segments():
    e = setpts_expr([(0.0, 2.0, 1.0), (2.0, 6.0, 0), (6.0, 8.0, 2.0)])
    assert e.count("clip(") == 2 and "if(" not in e
