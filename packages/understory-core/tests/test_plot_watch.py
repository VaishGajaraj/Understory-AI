import numpy as np
from understory_core.plot_watch import first_flags, wrong_flag_share
from understory_core.two_signal_watch import GROWING


def _signals(shape, seed=0):
    rng = np.random.default_rng(seed)
    return {name: {s: rng.normal(size=shape) for s in GROWING} for name in ("coherence", "vh-drop")}


def test_finds_all_of_a_big_clearing_while_flagging_one_percent_of_standing_forest():
    # A third of the forest is cleared and plainly changed. A cut-off that takes the top 1 % of
    # all forest could flag 1 in 33 of it; one set on standing forest has no such cap.
    signals = _signals((100, 300))
    cleared = np.zeros((100, 300), bool)
    cleared[:, :100] = True
    signals["coherence"]["summer"][cleared] += 100
    forest = np.ones_like(cleared)
    first = first_flags(signals, forest, ~cleared)
    # A few cleared cells pass by chance in spring; none is missed.
    assert (first[cleared] >= 0).all()
    assert (first[cleared] == 1).mean() > 0.98
    assert abs((first[~cleared] >= 0).mean() - 0.01) < 1e-9


def test_cells_outside_the_watched_forest_are_never_flagged():
    signals = _signals((40, 40))
    signals["vh-drop"]["fall"][0] = 100
    forest = np.ones((40, 40), bool)
    forest[0] = False
    first = first_flags(signals, forest, forest)
    assert (first[0] == -1).all()
    assert (first[1:] >= 0).any()


def test_wrong_flag_share_counts_whole_standing_blocks_only():
    stable = np.ones((5, 6), bool)  # the odd row is left out of 2 x 2 blocks
    stable[0, 0] = False
    flagged = np.zeros_like(stable)
    flagged[0, 2] = flagged[3, 5] = True
    flagged[0, 0] = True  # in a block that is not all standing
    assert wrong_flag_share(flagged, stable, 2) == (5, 0.4)
    assert wrong_flag_share(flagged, stable, 1) == (29, round(2 / 29, 4))
    assert wrong_flag_share(flagged, stable, 7) == (0, None)
