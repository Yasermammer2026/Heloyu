"""The test OAuth helper serialises sign-ins across parallel workers (regression: xdist identity mix-ups)."""

import asyncio
from pathlib import Path

from tests.support.oauth import provider_turn


async def test_sign_ins_take_turns_with_the_mock_identity_slot(tmp_path: Path) -> None:
    lock = tmp_path / "oauth.lock"
    inside = 0
    overlapped = False
    order: list[str] = []

    async def sign_in(name: str) -> None:
        nonlocal inside, overlapped
        async with provider_turn(lock):
            inside += 1
            overlapped = overlapped or inside > 1
            order.append(f"{name} in")
            await asyncio.sleep(0.05)  # queue, then the provider hands the identity out
            order.append(f"{name} out")
            inside -= 1

    await asyncio.gather(sign_in("a"), sign_in("b"), sign_in("c"))
    assert not overlapped
    assert len(order) == 6
    assert all(order[i].split()[0] == order[i + 1].split()[0] for i in range(0, 6, 2))


async def test_the_turn_is_released_when_a_sign_in_fails(tmp_path: Path) -> None:
    lock = tmp_path / "oauth.lock"
    try:
        async with provider_turn(lock):
            raise RuntimeError("provider down")
    except RuntimeError:
        pass
    async with asyncio.timeout(2):
        async with provider_turn(lock):
            pass
