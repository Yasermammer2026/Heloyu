"""Reads e-mail the API sent to the TEST Mailpit (compose.test.yaml), via its HTTP API."""

import asyncio
import os
import re
from dataclasses import dataclass

import httpx

CODE = re.compile(r"\b(\d{6})\b")


@dataclass(frozen=True)
class Mail:
    subject: str
    text: str
    html: str

    @property
    def code(self) -> str:
        match = CODE.search(self.text)
        assert match, f"no 6-digit code in e-mail {self.subject!r}"
        return match.group(1)


def _base() -> str:
    url = os.environ.get("TEST_MAILPIT_URL", "")
    assert url.startswith("http://127.0.0.1:"), "TEST_MAILPIT_URL must point at the local test Mailpit"
    return url


async def messages_to(address: str) -> list[Mail]:
    async with httpx.AsyncClient(base_url=_base(), timeout=10) as client:
        found = (await client.get("/api/v1/search", params={"query": f'to:"{address}"'})).json()["messages"]
        mails = []
        for summary in found:  # newest first
            detail = (await client.get(f"/api/v1/message/{summary['ID']}")).json()
            mails.append(Mail(subject=detail["Subject"], text=detail["Text"], html=detail["HTML"]))
        return mails


async def wait_for_mail(address: str, count: int = 1, wait_seconds: float = 10.0) -> list[Mail]:
    """Waits until `address` has at least `count` messages; returns them newest first."""
    deadline = asyncio.get_running_loop().time() + wait_seconds
    while True:
        mails = await messages_to(address)
        if len(mails) >= count:
            return mails
        if asyncio.get_running_loop().time() > deadline:
            raise AssertionError(f"expected {count} e-mail(s) to {address}, found {len(mails)}")
        await asyncio.sleep(0.2)
