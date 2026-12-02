import base64
import datetime
import json
import os


def _boto3():
    import boto3

    return boto3


def _botocore_exceptions():
    import botocore.exceptions

    return botocore.exceptions


class Storage:
    def __init__(self):
        credentials = get_credentials()
        self._credentials = credentials
        self.client = _boto3().client("s3", **credentials)
        self.bucket = os.environ["SamsaraFunctionStorageName"]

    def _get_client(self):
        credentials = get_credentials()
        if credentials != self._credentials:
            self._credentials = credentials
            self.client = _boto3().client("s3", **credentials)
        return self.client

    def put(self, Key: str, Body: bytes, **kwargs):
        return self._get_client().put_object(
            Bucket=self.bucket,
            Key=Key,
            Body=Body,
            **kwargs,
        )

    def get_body(self, Key: str, **kwargs) -> bytes:
        return self.get(Key, **kwargs)["Body"].read()

    def get(self, Key: str, **kwargs):
        return self._get_client().get_object(
            Bucket=self.bucket,
            Key=Key,
            **kwargs,
        )

    def delete(self, Key: str, **kwargs):
        return self._get_client().delete_object(
            Bucket=self.bucket,
            Key=Key,
            **kwargs,
        )

    def list_keys(self, Prefix: str = "", **kwargs) -> list[str]:
        response = self._get_client().list_objects_v2(
            Bucket=self.bucket,
            Prefix=Prefix,
            **kwargs,
        )
        return [
            obj.get("Key")
            for obj in response.get("Contents", [])
            if obj.get("Key")
        ]


class Database:
    def __init__(self, storage: Storage, namespace: str):
        self.storage = storage
        self.namespace = namespace.strip(" /")

    def __key(self, key: str) -> str:
        return f"{self.namespace}/{key}"

    def keys(self) -> list[str]:
        return [
            key.removeprefix(self.namespace + "/")
            for key in self.storage.list_keys(Prefix=self.namespace)
        ]

    def get(self, key: str) -> str | None:
        try:
            return self.storage.get_body(Key=self.__key(key)).decode("utf-8")
        except _botocore_exceptions().ClientError as e:
            if e.response["Error"]["Code"] == "NoSuchKey":
                return None
            raise e

    def get_dict(self, key: str) -> dict | None:
        value = self.get(key)
        if value is None:
            return None
        return json.loads(value)

    def put(self, key: str, value: str):
        return self.storage.put(Key=self.__key(key), Body=value.encode("utf-8"))

    def put_dict(self, key: str, value: dict):
        return self.put(key, json.dumps(value))

    def delete(self, key: str):
        return self.storage.delete(Key=self.__key(key))


_credentials: None | dict[str, str] = None
_credentials_expiration: datetime.datetime | None = None
_CREDENTIAL_REFRESH_MARGIN = datetime.timedelta(minutes=20)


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

    sts = _boto3().client("sts")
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


_storage: None | Storage = None


def get_storage() -> Storage:
    global _storage
    if _storage is not None:
        return _storage
    _storage = Storage()
    return _storage


_databases: dict[str, Database] = {}


def get_database(namespace: str | None = None) -> Database:
    if namespace is None:
        namespace = os.environ["SamsaraFunctionName"]
    if namespace in _databases:
        return _databases[namespace]
    _databases[namespace] = Database(get_storage(), namespace)
    return _databases[namespace]
