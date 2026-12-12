"""Private on-disk storage with content-based naming."""
from __future__ import annotations
from datetime import datetime, timezone
from hashlib import file_digest, sha256
from io import BytesIO
from pathlib import Path
import os
import re
import stat
from PIL import Image, ImageOps, UnidentifiedImageError

STORAGE_ROOT = Path(os.environ.get('STORAGE_DIR', str(Path(__file__).resolve().parent.parent / 'storage'))).resolve()
MAX_UPLOAD_BYTES = 15 * 1024 * 1024
MAX_IMAGE_PIXELS = 20_000_000
Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS
EXTENSIONS = {'PNG': '.png', 'JPEG': '.jpg', 'WEBP': '.webp', 'BMP': '.bmp', 'TIFF': '.tiff'}
MIME = {'PNG': 'image/png', 'JPEG': 'image/jpeg', 'WEBP': 'image/webp', 'BMP': 'image/bmp', 'TIFF': 'image/tiff'}


class InvalidImage(ValueError):
    pass


def validate_image(raw: bytes) -> tuple[Image.Image, str, str]:
    if not raw or len(raw) > MAX_UPLOAD_BYTES:
        raise InvalidImage('Ảnh rỗng hoặc vượt quá 15 MB.')
    try:
        with Image.open(BytesIO(raw)) as check:
            fmt = check.format or ''
            if fmt not in EXTENSIONS:
                raise InvalidImage('Chỉ hỗ trợ PNG, JPG, WEBP, BMP và TIFF.')
            if check.width * check.height > MAX_IMAGE_PIXELS:
                raise InvalidImage('Ảnh vượt quá giới hạn 20 triệu pixel.')
            check.verify()
        with Image.open(BytesIO(raw)) as opened:
            image = ImageOps.exif_transpose(opened)
            image.load()
            return image.convert('RGB'), MIME[fmt], EXTENSIONS[fmt]
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise InvalidImage('Tệp tải lên không phải ảnh hợp lệ hoặc ảnh quá lớn.') from exc


def store_original(raw: bytes, suffix: str) -> tuple[str, str, bool]:
    digest = sha256(raw).hexdigest()
    now = datetime.now(timezone.utc)
    folder = STORAGE_ROOT / 'images' / f'{now.year:04d}' / f'{now.month:02d}'
    folder.mkdir(parents=True, exist_ok=True)
    dest = folder / (digest + suffix)
    # O_EXCL ensures duplicate concurrent writes cannot overwrite existing bytes.
    created = False
    try:
        fd = os.open(dest, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        created = True
        with os.fdopen(fd, 'wb') as f:
            f.write(raw)
    except FileExistsError:
        pass
    return dest.relative_to(STORAGE_ROOT).as_posix(), digest, created


def get_original_path(relative: str) -> Path:
    path = (STORAGE_ROOT / relative).resolve()
    if not path.is_relative_to(STORAGE_ROOT):
        raise ValueError('Đường dẫn ngoài vùng lưu trữ.')
    return path


def remove_unreferenced_original(relative: str, digest: str) -> bool:
    """Remove one verified original. Caller must hold the SHA lock."""
    if not re.fullmatch(r'[0-9a-f]{64}', digest):
        raise ValueError('Invalid image digest')
    pattern = r'images/[0-9]{4}/(?:0[1-9]|1[0-2])/' + digest + r'\.(?:png|jpg|webp|bmp|tiff)'
    if not re.fullmatch(pattern, relative):
        raise ValueError('Invalid original path')

    def inspect_path():
        path = STORAGE_ROOT
        parts = relative.split('/')
        for index, part in enumerate(parts):
            path = path / part
            info = path.lstat()
            if (stat.S_ISLNK(info.st_mode)
                    or getattr(info, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
                raise ValueError('Original path contains a symbolic link or reparse point')
            expected_type = stat.S_ISREG if index == len(parts) - 1 else stat.S_ISDIR
            if not expected_type(info.st_mode):
                raise ValueError('Unexpected original path type')
        return path, info

    def identity(info):
        return info.st_dev, info.st_ino, info.st_mode, info.st_size, info.st_mtime_ns

    try:
        path, original = inspect_path()
        with path.open('rb') as stream:
            opened = os.fstat(stream.fileno())
            if identity(opened) != identity(original) or file_digest(stream, 'sha256').hexdigest() != digest:
                raise ValueError('Original file identity or digest differs')
        _, current = inspect_path()
        if identity(current) != identity(original):
            raise ValueError('Original changed during verification')
        path.unlink()
        return True
    except FileNotFoundError:
        return False
