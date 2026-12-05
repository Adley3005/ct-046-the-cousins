import pytest

from app.agents.presupuesto import comparar_disponible


@pytest.mark.parametrize(
    ("monto", "estado", "diferencia"),
    [
        (None, None, None),
        (0, "debajo", 100_000),
        (99_999.5, "debajo", 0.5),
        (100_000, "dentro", None),
        (125_000, "dentro", None),
        (150_000, "dentro", None),
        (160_000, "encima", 10_000),
    ],
)
def test_comparar_disponible(monto, estado, diferencia):
    escenarios = [
        {"nombre": nombre, "min_soles": 100_000, "max_soles": 150_000}
        for nombre in ("Mínimo legal", "Preventivo recomendado", "Riesgo de no prevenir (ilustrativo)")
    ]

    resultado = comparar_disponible(escenarios, monto)

    for escenario in resultado[:2]:
        if estado is None:
            assert "comparacion" not in escenario
        else:
            assert escenario["comparacion"]["estado"] == estado
            assert escenario["comparacion"].get("diferencia_soles") == diferencia
    assert resultado[2] == escenarios[2]
    assert all("comparacion" not in escenario for escenario in escenarios)
