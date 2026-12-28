import asyncio

import pytest

from harness import Harness


def test_guards():
    class Fake:
        n = 0

        async def ainvoke(self, args):
            self.n += 1
            if self.n == 1:
                raise ConnectionError()
            return "{}"

    async def exercise():
        h = Harness({"read": Fake()}, ["read"], budget=2)
        with pytest.raises(PermissionError):
            await h.call("write")
        await h.call("read", secret="sensitive")
        assert len(h.trace) == 2 and "sensitive" not in str(h.trace)
        with pytest.raises(RuntimeError):
            await h.call("read")

    asyncio.run(exercise())


def test_timeout():
    class Slow:
        async def ainvoke(self, args):
            await asyncio.sleep(1)

    async def exercise():
        h = Harness({"read": Slow()}, ["read"], timeout=0.01)
        with pytest.raises(TimeoutError):
            await h.call("read")
        assert len(h.trace) == 2

    asyncio.run(exercise())
