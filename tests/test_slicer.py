from io import StringIO

import pytest

from impresora_cli.slicer import estimates


def test_estimates_use_pla_density_even_if_slicer_reports_zero_grams():
    gcode = StringIO("""G28
; filament used [mm] = 18588.07
; total filament used [g] = 0.00
; estimated printing time (normal mode) = 5h 52m 41s
; estimated printing time (silent mode) = 6h 11m 20s
""")
    assert estimates(gcode) == {"tiempo": "5h 52m 41s", "filamento_m": 18.588, "filamento_g": 55.44}


def test_estimates_require_normal_time_and_length():
    with pytest.raises(ValueError, match="tiempo estimado"):
        estimates(["; filament used [mm] = 100\n"])
