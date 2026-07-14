import asyncio
import websockets
import json

async def test_ws():
    uri = "ws://localhost:5173/ws"
    async with websockets.connect(uri) as websocket:
        await websocket.send(json.dumps({"type": "run", "code": "print('hello world')"}))
        while True:
            try:
                response = await websocket.recv()
                print("Received:", response)
                data = json.loads(response)
                if data.get("type") in ["done", "error"]:
                    break
            except websockets.exceptions.ConnectionClosed:
                print("Connection closed")
                break

asyncio.run(test_ws())
