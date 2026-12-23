"""Fixed units and broad data-entry bounds for synthetic exercises only."""

from typing import NamedTuple


class Measurement(NamedTuple):
    label: str
    loinc: str
    unit: str
    ucum: str
    minimum: int
    maximum: int
    places: int = 0


VITALS = {
    "pulse": Measurement("Heart rate", "8867-4", "beats/min", "/min", 1, 350),
    "respirations": Measurement(
        "Respiratory rate", "9279-1", "breaths/min", "/min", 1, 150
    ),
    "temperature": Measurement("Body temperature", "8310-5", "°C", "Cel", 20, 50, 1),
    "saturation": Measurement("Oxygen saturation", "2708-6", "%", "%", 0, 100),
    "height": Measurement("Height", "8302-2", "cm", "cm", 10, 300, 1),
    "weight": Measurement("Weight", "29463-7", "kg", "kg", 0, 1000, 3),
}
SYSTOLIC = Measurement("Systolic pressure", "8480-6", "mmHg", "mm[Hg]", 1, 400)
DIASTOLIC = Measurement("Diastolic pressure", "8462-4", "mmHg", "mm[Hg]", 1, 300)
INPUTS = {**VITALS, "systolic": SYSTOLIC, "diastolic": DIASTOLIC}
