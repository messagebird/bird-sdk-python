import json
import pickle

from bird._exceptions import ErrorType
from bird._generated import EmailMessageStatus
from bird._models import BaseModel


def test_enum_prints_and_formats_as_its_value() -> None:
    for member, value in ((EmailMessageStatus.accepted, "accepted"), (ErrorType.auth, "auth_error")):
        assert str(member) == value
        assert f"{member}" == value
        assert f"{member:>12}" == value.rjust(12)
        assert member == value
        assert json.dumps(member) == f'"{value}"'
        assert pickle.loads(pickle.dumps(member)) is member


def test_enum_round_trips_through_a_model() -> None:
    class Holder(BaseModel):
        status: EmailMessageStatus

    held = Holder.model_validate({"status": "accepted"})
    assert held.status is EmailMessageStatus.accepted
    assert held.model_dump(mode="json") == {"status": "accepted"}
    assert held.model_dump_json() == '{"status":"accepted"}'
