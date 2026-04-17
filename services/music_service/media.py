import mimetypes
import re
from io import BytesIO
from pathlib import Path

import boto3
from botocore.client import Config
from mutagen import File as MutagenFile

from config import settings


def get_s3_client():
    return boto3.client(
        "s3",
        endpoint_url=settings.minio_endpoint,
        aws_access_key_id=settings.minio_access_key,
        aws_secret_access_key=settings.minio_secret_key,
        config=Config(signature_version="s3v4"),
        region_name="us-east-1",
    )


def sanitize_slug(value: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", value.strip().lower()).strip("-")
    return slug or "item"


def upload_binary(key: str, content: bytes, content_type: str | None = None) -> str:
    s3 = get_s3_client()
    guessed_type = content_type or mimetypes.guess_type(key)[0] or "application/octet-stream"
    s3.put_object(
        Bucket=settings.minio_bucket,
        Key=key,
        Body=content,
        ContentType=guessed_type,
    )
    return key


def detect_audio_duration(filename: str, content: bytes) -> int:
    audio = MutagenFile(BytesIO(content))
    if audio is None or not getattr(audio, "info", None) or getattr(audio.info, "length", None) is None:
        raise ValueError("Unable to detect audio duration")
    return max(1, int(round(audio.info.length)))
