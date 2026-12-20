from __future__ import annotations

from secrets import compare_digest
from socketserver import StreamRequestHandler, ThreadingUnixStreamServer
from typing import TYPE_CHECKING, Any

from pydantic import TypeAdapter, ValidationError

from .protocol import MAX_REQUEST, MAX_RESPONSE, AgentError, Request, check_private

if TYPE_CHECKING:
    from .runtime import Runtime

output = TypeAdapter(Any)


class AgentServer(ThreadingUnixStreamServer):
    daemon_threads = True

    def __init__(self, runtime: Runtime, token: str, socket_path):
        self.runtime = runtime
        self.token = token
        super().__init__(str(socket_path), AgentHandler)

    def handle_error(self, request, client_address):
        # Socket errors and request contents have no place in the console.
        pass


class AgentHandler(StreamRequestHandler):
    timeout = 5

    def handle(self):
        frame = self.rfile.readline(MAX_REQUEST + 1)
        try:
            if len(frame) > MAX_REQUEST or not frame.endswith(b"\n"):
                raise AgentError(400, "Invalid local runtime request.")
            request = Request.model_validate_json(frame)
            if not compare_digest(request.token.encode(), self.server.token.encode()):
                raise AgentError(403, "Local runtime authentication failed.")
            result = self.server.runtime.dispatch(request.command)
            response = output.dump_json({"result": result})
            if len(response) >= MAX_RESPONSE:
                raise AgentError(503, "The local runtime response is too large.")
        except ValidationError:
            response = b'{"status":400,"detail":"Invalid local runtime request."}'
        except AgentError as error:
            response = output.dump_json({"status": error.status, "detail": error.detail})
        except Exception:
            response = b'{"status":503,"detail":"The runtime could not read its local state. Check the runtime setup."}'
        self.wfile.write(response + b"\n")


def serve(runtime: Runtime, token: str) -> None:
    socket_path = runtime.store.directory / "agent.sock"
    if len(bytes(socket_path)) > 103:
        raise AgentError(400, "The runtime socket path is too long. Use a shorter VIBEHUB_DATA_DIR.")
    try:
        check_private(socket_path, socket_file=True)
    except FileNotFoundError:
        pass
    else:
        socket_path.unlink()
    with AgentServer(runtime, token, socket_path) as server:
        socket_path.chmod(0o600)
        print("Local VibeHub runtime agent ready.", flush=True)
        try:
            server.serve_forever()
        finally:
            socket_path.unlink(missing_ok=True)
