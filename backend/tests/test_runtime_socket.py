import errno
import json
import socket
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from types import SimpleNamespace

import pytest

from runtime_agent.protocol import AgentError, Availability, LocalAgent, Query
from runtime_agent.server import AgentServer
from runtime_agent.store import Store


def test_control_socket_requires_the_local_token_and_private_permissions():
    with TemporaryDirectory(prefix="vh04-ipc-", dir="/tmp") as directory:
        store = Store(Path(directory))
        store.prepare()
        _, token = store.identity()
        path = store.directory / "agent.sock"
        calls = []

        def dispatch(command):
            calls.append(command.operation)
            return Availability(available=True, architecture="arm64")

        try:
            server = AgentServer(SimpleNamespace(dispatch=dispatch), token, path)
        except PermissionError as error:
            if error.errno == errno.EPERM:
                pytest.skip("This environment disallows Unix socket binding.")
            raise
        with server:
            path.chmod(0o600)
            worker = Thread(target=server.serve_forever, daemon=True)
            worker.start()
            try:
                with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as outsider:
                    outsider.settimeout(2)
                    outsider.connect(str(path))
                    outsider.sendall(json.dumps({
                        "token": "a" * 43, "command": {"operation": "status"},
                    }).encode() + b"\n")
                    with outsider.makefile("rb") as stream:
                        assert json.loads(stream.readline())["status"] == 403
                assert calls == []
                client = LocalAgent(store.directory)
                assert client.call(Query(operation="status"), Availability).available
                assert calls == ["status"]
                path.chmod(0o660)
                with pytest.raises(AgentError, match="agent is unavailable"):
                    client.call(Query(operation="status"), Availability)
                assert calls == ["status"]
            finally:
                server.shutdown()
                worker.join(timeout=3)
