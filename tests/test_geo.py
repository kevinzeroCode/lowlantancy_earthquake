import math

import pytest

from earthquake.geo import H3GeoIndex, haversine_km


def test_h3_resolution_is_configurable():
    geo = H3GeoIndex(resolution=7)

    cell = geo.cell_for_location(25.033, 121.5654)

    assert isinstance(cell, str)
    assert geo.resolution == 7


def test_invalid_coordinates_are_rejected():
    geo = H3GeoIndex(resolution=7)

    with pytest.raises(ValueError, match="latitude"):
        geo.cell_for_location(91.0, 121.5654)

    with pytest.raises(ValueError, match="longitude"):
        geo.cell_for_location(25.033, 181.0)


def test_invalid_resolution_is_rejected():
    with pytest.raises(ValueError, match="resolution"):
        H3GeoIndex(resolution=16)


def test_radius_cells_include_center_cell():
    geo = H3GeoIndex(resolution=7)

    center = geo.cell_for_location(25.033, 121.5654)
    cells = geo.cells_for_radius(25.033, 121.5654, radius_km=10)

    assert center in cells


def test_radius_cells_reject_non_positive_radius():
    geo = H3GeoIndex(resolution=7)

    with pytest.raises(ValueError, match="radius"):
        geo.cells_for_radius(25.033, 121.5654, radius_km=0)


def test_haversine_distance_between_taipei_and_hualien_is_reasonable():
    distance = haversine_km(25.033, 121.5654, 23.9911, 121.6112)

    assert math.isclose(distance, 115.9, rel_tol=0.05)
