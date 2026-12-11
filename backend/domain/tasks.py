from core.errors import DomainError
from domain.inference import assess


def run(conn,kind,payload):
    if kind!="assess-glaze-flow":
        raise DomainError(400,"Unsupported ceramic sample job")
    return assess(conn,payload["trial_id"])
