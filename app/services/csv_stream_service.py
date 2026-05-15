import csv
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Iterator, TextIO


class FileRejectedError(ValueError):
    pass


@dataclass(frozen=True)
class CsvRow:
    row_number: int
    data: dict[str, str]


def _read_headers_from_handle(handle: Iterable[str]) -> list[str]:
    try:
        reader = csv.reader(handle)
        return next(reader)
    except UnicodeDecodeError as exc:
        raise FileRejectedError("Encoding is invalid") from exc
    except StopIteration as exc:
        raise FileRejectedError("CSV file is empty") from exc
    except csv.Error as exc:
        raise FileRejectedError("CSV cannot be parsed") from exc


def validate_headers_from_handle(handle: Iterable[str], required_headers: set[str]) -> list[str]:
    headers = _read_headers_from_handle(handle)
    if not headers:
        raise FileRejectedError("CSV file is empty")
    normalized = [header.strip() for header in headers]
    duplicates = sorted({header for header in normalized if normalized.count(header) > 1})
    if duplicates:
        raise FileRejectedError(f"Duplicate header columns: {', '.join(duplicates)}")
    missing = sorted(required_headers - set(normalized))
    if missing:
        raise FileRejectedError(f"Required headers are missing: {', '.join(missing)}")
    return normalized


def stream_csv_chunks_from_handle(handle: Iterable[str], chunk_size: int) -> Iterator[list[CsvRow]]:
    try:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            raise FileRejectedError("CSV file is empty")
        chunk: list[CsvRow] = []
        for row_number, row in enumerate(reader, start=2):
            if row and all((value is None or str(value).strip() == "") for value in row.values()):
                continue
            chunk.append(CsvRow(row_number=row_number, data=dict(row)))
            if len(chunk) >= chunk_size:
                yield chunk
                chunk = []
        if chunk:
            yield chunk
    except UnicodeDecodeError as exc:
        raise FileRejectedError("Encoding is invalid") from exc
    except csv.Error as exc:
        raise FileRejectedError("CSV cannot be parsed") from exc


def validate_headers(file_path: Path, required_headers: set[str]) -> list[str]:
    with file_path.open("r", encoding="utf-8-sig", newline="") as handle:
        return validate_headers_from_handle(handle, required_headers)


def stream_csv_chunks(file_path: Path, chunk_size: int) -> Iterator[list[CsvRow]]:
    with file_path.open("r", encoding="utf-8-sig", newline="") as handle:
        yield from stream_csv_chunks_from_handle(handle, chunk_size)
