"""Fixed TCP forwarding program for the agent's ingress container."""

import asyncio
import socket
import sys


async def pipe(source, destination):
    while chunk := await source.read(65536):
        destination.write(chunk)
        await destination.drain()
    destination.write_eof()


async def serve(gateway, target, port):
    # A UDP connect selects the ingress interface without sending any packets.
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as route:
        route.connect((gateway, 9))
        ingress = route.getsockname()[0]
    limit = asyncio.Semaphore(64)

    async def forward(browser, browser_socket):
        app_socket = None
        try:
            if limit.locked():
                return
            async with limit:
                app, app_socket = await asyncio.wait_for(asyncio.open_connection(target, port), timeout=3)
                try:
                    async with asyncio.TaskGroup() as tasks:
                        tasks.create_task(pipe(browser, app_socket))
                        tasks.create_task(pipe(app, browser_socket))
                except* OSError:
                    pass
        except OSError:
            pass
        finally:
            if app_socket is not None:
                app_socket.close()
            browser_socket.close()

    server = await asyncio.start_server(forward, ingress, 8080)
    async with server:
        await server.serve_forever()


if __name__ == "__main__":
    asyncio.run(serve(sys.argv[1], sys.argv[2], int(sys.argv[3])))
