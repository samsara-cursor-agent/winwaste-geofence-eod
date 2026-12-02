import datetime
import json
import os
from typing import Callable

_credentials: None | dict[str, str] = None
_credentials_expiration: datetime.datetime | None = None
_CREDENTIAL_REFRESH_MARGIN = datetime.timedelta(minutes=20)


def _boto3():
    import boto3

    return boto3


def _normalize_expiration(
    value: str | datetime.datetime,
) -> datetime.datetime:
    if isinstance(value, str):
        value = datetime.datetime.fromisoformat(value.replace("Z", "+00:00"))
    if value.tzinfo is None:
        value = value.replace(tzinfo=datetime.timezone.utc)
    return value.astimezone(datetime.timezone.utc)


def get_credentials(force_refresh: bool = False) -> dict[str, str]:
    global _credentials, _credentials_expiration
    refresh_deadline = (
        datetime.datetime.now(datetime.timezone.utc) + _CREDENTIAL_REFRESH_MARGIN
    )
    cache_is_valid = (
        _credentials is not None
        and _credentials_expiration is not None
        and refresh_deadline < _credentials_expiration
    )
    if cache_is_valid and not force_refresh:
        return _credentials

    boto3 = _boto3()
    sts = boto3.client("sts")
    res = sts.assume_role(
        RoleArn=os.environ["SamsaraFunctionExecRoleArn"],
        RoleSessionName=os.environ["SamsaraFunctionName"],
    )
    credentials = res["Credentials"]
    _credentials = {
        "aws_access_key_id": credentials["AccessKeyId"],
        "aws_secret_access_key": credentials["SecretAccessKey"],
        "aws_session_token": credentials["SessionToken"],
    }
    _credentials_expiration = _normalize_expiration(credentials["Expiration"])
    return _credentials


_secrets: None | dict[str, str] = None


def get_secrets(
    credentials: None | dict[str, str] = None, force_refresh=False
) -> dict[str, str]:
    global _secrets
    if _secrets is not None and not force_refresh:
        return _secrets

    # Local simulator / unit tests
    local = os.environ.get("SamsaraFunctionLocalSecretsJson")
    if local is not None and not os.environ.get("SamsaraFunctionSecretsPath"):
        _secrets = json.loads(local or "{}")
        return _secrets

    if credentials is None:
        credentials = get_credentials()

    boto3 = _boto3()
    ssm = boto3.client("ssm", **credentials)
    res = ssm.get_parameter(
        Name=os.environ["SamsaraFunctionSecretsPath"], WithDecryption=True
    )["Parameter"]["Value"]

    _secrets = json.loads(res) if res != "null" else {}
    return _secrets


def apply_to_env(secrets: dict[str, str]) -> Callable[[], None]:
    env_before = os.environ.copy()
    os.environ.update(secrets)

    def cleanup():
        os.environ.clear()
        os.environ.update(env_before)

    return cleanup
