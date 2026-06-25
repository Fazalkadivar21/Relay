from __future__ import annotations

from litellm.proxy import proxy_cli


def main() -> None:
    proxy_cli.ProxyInitializationHelpers._get_loop_type = staticmethod(lambda: "asyncio")
    proxy_cli.run_server()


if __name__ == "__main__":
    main()
