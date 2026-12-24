from datetime import datetime, timezone
from typing import Annotated

from pydantic import AfterValidator


def _as_utc(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


# The database stores naive UTC; responses must say so or browsers read it as local time.
UTCDatetime = Annotated[datetime, AfterValidator(_as_utc)]
