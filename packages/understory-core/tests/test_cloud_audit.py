import numpy as np
from understory_core.cloud_audit import DROPS, KEEPS, NO_CLOUD, views
from understory_core.public_coherence import TILE_PX
from understory_core.s2_cloud import (
    add_day,
    clear_in_every,
    mgrs_squares,
    pick_products,
    sensing_date,
    visible_both_halves,
)

A = (
    "L2/tiles/10/T/DQ/S2A_MSIL2A_20200101T191811_N{b}_R056_T10TDQ_{m}.SAFE/GRANULE/x/"
    "IMG_DATA/R60m/T10TDQ_20200101T191811_SCL_60m.jp2"
)


def test_mgrs_squares_name_known_points():
    # Products named T10TDQ, T10TDR and T21MXN are in the 2020 archive for these squares.
    lat = np.array([44.9, 45.2, -6.5])
    lon = np.array([-123.5, -123.5, -55.5])
    assert mgrs_squares(lat, lon) == ["10TDQ", "10TDR", "21MXN"]


def test_pick_products_keeps_the_reprocessed_product_once():
    old = A.format(b="0214", m="20200101T231904")
    new = A.format(b="0500", m="20230425T192053")
    assert pick_products([old, new, old]) == [new]
    assert sensing_date(new) == "20200101"


def test_add_day_counts_clear_and_seen_separately():
    clear = np.zeros((12, 1, 3), np.uint8)
    seen = np.zeros((12, 1, 3), np.uint8)
    add_day(np.array([[4, 9, 0]], np.uint8), 2, clear, seen)
    assert clear[2].tolist() == [[1, 0, 0]] and seen[2].tolist() == [[1, 1, 0]]


def test_visible_needs_a_clear_look_in_each_half_of_the_year():
    clear = np.zeros((12, 1, 3), np.uint8)
    clear[1, 0, 0] = clear[8, 0, 0] = 1
    clear[1, 0, 1] = clear[2, 0, 1] = 1
    clear[10, 0, 2] = 1
    assert visible_both_halves(clear).tolist() == [[True, False, False]]


def test_views_keep_or_drop_hidden_cells():
    lost = np.array([0.5, 0.5, 0.0, 0.0])
    visible = np.array([True, False, True, False])
    v = views(lost, visible)
    assert v[NO_CLOUD].tolist() == [True, True, False, False]
    assert v[KEEPS].tolist() == [True, False, False, False]
    assert v[DROPS].tolist() == [True, True, False, True]
    assert TILE_PX == 1200


def test_clear_in_every_quarter_needs_one_look_per_quarter():
    clear = np.zeros((12, 1, 2), np.uint8)
    clear[[0, 4, 7, 11], 0, 0] = 1
    clear[[0, 4, 7], 0, 1] = 1
    assert clear_in_every(clear, 3).tolist() == [[True, False]]
    assert not clear_in_every(clear, 1).any()
