def test_signed_depth_reads_the_requested_direction():
    import numpy as np
    import pytest
    import xarray as xr
    from understory_detect.detectors import signed_depth

    z = xr.DataArray(np.array([-4.0, 0.0, 4.0]))
    assert signed_depth(z, "loss").values.tolist() == [-4.0, 0.0, 4.0]
    assert signed_depth(z, "gain").values.tolist() == [4.0, 0.0, -4.0]
    assert signed_depth(z, "both").values.tolist() == [4.0, 0.0, 4.0]
    with pytest.raises(ValueError):
        signed_depth(z, "sideways")


def test_loss_only_misses_a_coherence_gain_that_two_sided_finds():
    from understory_core.aoi import AreaOfInterest
    from understory_core.stack import CoherenceStack
    from understory_detect.detectors import V1Config, V1PhysicsDetector
    from understory_detect.synthetic import (
        CLEARING_GAIN_SCENE,
        PlantedDisturbance,
        generate_scene,
    )

    scene = CLEARING_GAIN_SCENE.model_copy(
        update={
            "n_pixels": 60,
            "disturbances": [
                PlantedDisturbance(
                    id="gain",
                    shape="blob",
                    center=(0.5, 0.5),
                    size_px=10,
                    coherence=0.3,
                    from_step=8,
                )
            ],
        }
    )
    aoi = AreaOfInterest.model_validate(
        {
            "name": "gain",
            "geometry": {
                "type": "Polygon",
                "coordinates": [
                    [
                        [-55.025, -7.025],
                        [-54.975, -7.025],
                        [-54.975, -6.975],
                        [-55.025, -6.975],
                        [-55.025, -7.025],
                    ]
                ],
            },
        }
    )
    stack = CoherenceStack(generate_scene(scene), aoi)
    config = {
        "baseline": {"window_pairs": 8, "min_history_pairs": 4, "anomaly_sigma": 3.0},
        "filters": {"min_persistence_pairs": 2, "min_cluster_pixels": 12, "min_linearity": 0.0},
        "environmental_sigma": 0.03,
    }
    loss = V1PhysicsDetector(V1Config.model_validate(config))
    both = V1PhysicsDetector(V1Config.model_validate({**config, "direction": "both"}))
    assert loss.detect(stack) == []
    found = both.detect(stack)
    assert len(found) == 1
    assert both.diagnostics is not None and both.diagnostics.direction == "both"
