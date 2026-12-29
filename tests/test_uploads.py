import asyncio
import base64
import io
import runpy
import os
from pathlib import Path
import pytest
import openpyxl
from fastapi import HTTPException


@pytest.fixture
def student(monkeypatch):
    for k, v in dict(
        SERVICE="student",
        ORIGIN="http://localhost",
        PASSWORD="unused",
        DOMAIN="srmap.edu.in",
        PHOTO_HOSTS="srmap.edu.in",
    ).items():
        monkeypatch.setenv(k, v)
    return runpy.run_path(
        str(
            Path(__file__).resolve().parents[1] / "services/student-service/app/main.py"
        )
    )


def test_unapproved_url(student):
    for url in (
        "http://srmap.edu.in/id",
        "https://srmap.edu.in.attacker.invalid/id",
        "https://bad.invalid@srmap.edu.in/id",
        "https://srmap.edu.in:8000/path",
    ):
        with pytest.raises(HTTPException) as error:
            asyncio.run(student["photo"](url))
        assert error.value.status_code == 422


def test_import_preview(student):
    async def empty(*args):
        return []

    student["upload"].__globals__["rows"] = empty
    book = openpyxl.Workbook()
    book.active.append(
        ["name", "registration", "email", "department", "programme", "year", "semester"]
    )
    for i in range(2):
        book.active.append(
            ["Example", "A1", "example@srmap.edu.in", "Sports", "Test", 1, 1]
        )
    out = io.BytesIO()
    book.save(out)
    x = student["Batch"](content=base64.b64encode(out.getvalue()).decode(), excel=True)
    result = asyncio.run(student["upload"](x))
    assert (
        result["valid"] == 1
        and list(result["errors"]) == [3]
        and not result["imported"]
    )
    with pytest.raises(HTTPException) as error:
        asyncio.run(student["upload"](student["Batch"](content="invalid", excel=True)))
    assert error.value.status_code == 422
