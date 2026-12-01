import numpy as np
from PIL import Image

from impresora_cli.mesh import FACE, load, save_stl, separate


def test_separate_two_interleaved_cubes(tmp_path):
    corners = np.array([[x, y, z] for x in (0, 1) for y in (0, 1) for z in (0, 1)])
    quads = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1),
             (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    triangles = corners[np.array([t for a, b, c, d in quads for t in ((a, b, c), (a, c, d))])]
    mesh = np.zeros(24, dtype=FACE)
    mesh["vertices"][::2] = triangles + [10, 0, 0]
    mesh["vertices"][1::2] = triangles
    source = tmp_path / "cubes.stl"
    save_stl(source, mesh)
    result = separate(source, tmp_path / "piezas")
    assert len(result["piezas"]) == 2
    for i, start in enumerate((10, 0), 1):
        part = load(tmp_path / "piezas" / f"pieza_{i}.stl")
        assert len(part) == 12
        np.testing.assert_array_equal(part["vertices"], triangles + [start, 0, 0])
    with Image.open(result["vistas"]) as sheet:
        assert sheet.size == (800, 432)
        assert all(p.getextrema()[0] < 248 for p in (sheet.crop((0, 0, 400, 400)), sheet.crop((400, 0, 800, 400))))
