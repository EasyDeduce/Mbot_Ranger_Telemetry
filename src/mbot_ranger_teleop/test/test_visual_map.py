"""Exercise real feature extraction and pose recovery on a repeatable camera route."""
import cv2
import numpy as np

from mbot_ranger_teleop.visual_map import VisualMap


def test_map_tracks_and_recovers_in_the_same_coordinate_system():
    rng = np.random.default_rng(43)
    scene = rng.uniform([-3, -1.5, 4], [3, 1.5, 10], (250, 3))
    textures = rng.integers(0, 256, (len(scene), 13, 13), dtype=np.uint8)
    K = np.array([[520., 0, 320], [0, 520., 180], [0, 0, 1.]])
    mapper = VisualMap(K, None)

    def view(x):
        projected = (scene - [x, 0, 0]) @ K.T
        pixels = np.rint(projected[:, :2] / projected[:, 2:]).astype(int)
        image = np.full((360, 640), 90, np.uint8)
        for (u, v), patch in zip(pixels, textures):
            if 7 < u < 633 and 7 < v < 353:
                image[v-6:v+7, u-6:u+7] = patch
        return image

    cv2.setRNGSeed(17)
    mapper.update(view(0))
    for x in [0.24, 0.48, 0.72, 0.96]:
        assert mapper.update(view(x))[0] == "Tracking"
    assert mapper.path[-1][0] > 2
    previous = mapper.path.copy()
    assert mapper.update(np.zeros((360, 640), np.uint8))[1] == 0
    assert mapper.path == previous
    assert mapper.update(view(0))[0] == "Tracking"
    assert np.linalg.norm(mapper.path[-1]) < 0.3
