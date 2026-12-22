"""Access the local vLLM HTTP API."""

import json
from dataclasses import dataclass
from http.client import HTTPResponse
from ipaddress import IPv4Address
from urllib.request import Request, urlopen


@dataclass(frozen=True)
class Server:
    """Configure the API address published by Docker.

    Parameters
    ----------
    host : str
        IPv4 address to bind on the Spark.
    port : int
        TCP port used by both vLLM and the published API.
    """

    host: str = "127.0.0.1"
    port: int = 8000

    def __post_init__(self) -> None:
        """Validate the IPv4 address and TCP port."""
        IPv4Address(self.host)
        if type(self.port) is not int or not 1 <= self.port <= 65535:
            raise ValueError("port must be an integer between 1 and 65535.")

    @property
    def client_host(self) -> str:
        """str: Address for local clients, including wildcard bindings."""
        return "127.0.0.1" if self.host == "0.0.0.0" else self.host

    @property
    def url(self) -> str:
        """str: Base URL shared by health, tokenisation and chat requests."""
        return f"http://{self.client_host}:{self.port}"

    @property
    def health_url(self) -> str:
        """str: Endpoint polled during startup."""
        return f"{self.url}/health"

    def is_healthy(self) -> bool:
        """Check whether the health endpoint returns HTTP 200.

        Returns
        -------
        bool
            False while the endpoint is unavailable or returns an error.
        """
        try:
            with urlopen(
                self.health_url,
                timeout=5,
            ) as response:
                return response.status == 200
        except OSError:
            return False

    def post(self, path: str, payload: dict[str, object], timeout: int) -> HTTPResponse:
        """Send a JSON request and leave the response open for streaming.

        Parameters
        ----------
        path : str
            API path beginning with a slash.
        payload : dict
            JSON request body.
        timeout : int
            Socket timeout in seconds.

        Returns
        -------
        HTTPResponse
            Response to be closed by the caller.
        """
        request = Request(
            self.url + path,
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json"},
        )
        return urlopen(
            request,
            timeout=timeout,
        )
