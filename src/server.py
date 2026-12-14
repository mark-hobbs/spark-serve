import json
from dataclasses import dataclass
from http.client import HTTPResponse
from ipaddress import IPv4Address
from urllib.request import Request, urlopen


@dataclass(frozen=True)
class Server:
    """The address Docker publishes on the Spark."""

    host: str = "127.0.0.1"
    port: int = 8000

    def __post_init__(self) -> None:
        IPv4Address(self.host)
        if type(self.port) is not int or not 1 <= self.port <= 65535:
            raise ValueError("port must be an integer between 1 and 65535.")

    @property
    def client_host(self) -> str:
        return "127.0.0.1" if self.host == "0.0.0.0" else self.host

    @property
    def url(self) -> str:
        return f"http://{self.client_host}:{self.port}"

    def healthy(self) -> bool:
        try:
            with urlopen(f"{self.url}/health", timeout=5) as response:
                return response.status == 200
        except OSError:
            return False

    def post(self, path: str, payload: dict, timeout: int) -> HTTPResponse:
        request = Request(
            self.url + path,
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json"},
        )
        return urlopen(request, timeout=timeout)
