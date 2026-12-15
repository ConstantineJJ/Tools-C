"""Verified local copy or Local Files MCP pull. Return metadata, never file content."""
import argparse
import base64
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile


def identity(path):
    digest = hashlib.sha256()
    size = 0
    with Path(path).open('rb') as src:
        while chunk := src.read(1024 * 1024):
            digest.update(chunk)
            size += len(chunk)
    return size, digest.hexdigest()


@contextmanager
def _receive(destination, size, digest):
    if type(size) is not int or size < 0 or not re.fullmatch('[a-f0-9]{64}', digest):
        raise ValueError('Invalid source identity')
    target = Path(destination).absolute()
    if os.path.lexists(target):
        raise FileExistsError(target)
    receipt = {}
    stream = tempfile.NamedTemporaryFile(dir=target.parent, delete=False)
    temp = Path(stream.name)
    try:
        with stream:
            yield stream, receipt
            stream.flush()
            os.fsync(stream.fileno())
        if identity(temp) != (size, digest):
            raise ValueError('Size or SHA-256 mismatch')
        # Atomic no-clobber publication, including a concurrent destination creator.
        os.link(temp, target)
        if not temp.samefile(target) or identity(target) != (size, digest):
            raise OSError('Published file verification failed')
        receipt.update(status='PASS', destination=str(target), bytes=size, sha256=digest, verified=True)
    finally:
        temp.unlink(missing_ok=True)


def transfer(source, destination, *, expected_sha256=None):
    source = Path(source)
    if not source.is_file():
        raise ValueError('A regular source file is required')
    size, digest = identity(source)
    if expected_sha256 is not None and expected_sha256 != digest:
        raise ValueError('Unexpected source SHA-256')
    with _receive(destination, size, digest) as (out, receipt):
        with source.open('rb') as src:
            while chunk := src.read(1024 * 1024):
                if out.tell() + len(chunk) > size:
                    raise ValueError('Source grew during transfer')
                out.write(chunk)
    return receipt


async def pull(session, source, destination, *, max_bytes=256*1024*1024, expected_sha256=None):
    """Use an already authorized MCP ClientSession. No listener or credentials here."""
    revision = None

    async def items(tool, **params):
        nonlocal revision
        for _ in range(4096):
            result = await session.call_tool(tool, dict(path=source, **params))
            # SDK 2.x uses snake_case, 1.x exposes wire aliases.
            if hasattr(result, 'structured_content'):
                page, failed = result.structured_content, result.is_error
            else:
                page, failed = result.structuredContent, result.isError
            if failed or not page or page['status'] != 'ok' or page.get('errors'):
                raise ValueError('Incomplete Local Files response')
            if revision is None:
                revision = page['source_revision']
            if not revision or page['source_revision'] != revision:
                raise ValueError('Source changed during transfer')
            for item in page['items']:
                yield item
            if not page['next_cursor']:
                if page['truncated']:
                    raise ValueError('Missing continuation')
                return
            params['cursor'] = page['next_cursor']
        raise ValueError('Too many pages')

    info, = [item async for item in items('file_hash', algorithm='sha256')]
    size, digest = info['size'], info['digest']
    if info['algorithm'] != 'sha256' or size > max_bytes:
        raise ValueError('Invalid algorithm or artifact exceeds budget')
    if expected_sha256 is not None and expected_sha256 != digest:
        raise ValueError('Unexpected source SHA-256')
    with _receive(destination, size, digest) as (out, receipt):
        for offset in range(0, size, 16384):
            length = min(16384, size-offset)
            encoded = ''
            async for row in items('file_read', mode='range', representation='base64',
                                   offset=offset, length=length):
                if (row['size'], row['offset'], row['bytes'], row['representation'],
                        row['character_offset']) != (size, offset, length, 'base64', len(encoded)):
                    raise ValueError('Invalid artifact segment')
                encoded += row['content']
                if len(encoded) > 4*((length+2)//3):
                    raise ValueError('Oversized artifact segment')
            data = base64.b64decode(encoded, validate=True)
            if len(data) != length:
                raise ValueError('Incomplete artifact range')
            out.write(data)
    return receipt


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source')
    parser.add_argument('destination')
    parser.add_argument('--sha256')
    args = parser.parse_args()
    print(json.dumps(transfer(args.source, args.destination, expected_sha256=args.sha256)))
