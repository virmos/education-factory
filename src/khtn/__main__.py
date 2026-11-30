import argparse
from urllib.parse import urlparse
import uvicorn
from khtn.config import local_settings, Settings
from khtn.main import create_app


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--local", action="store_true", help="Explicit isolated synthetic mode")
    parser.add_argument("--with-inference",action="store_true",help="Use explicit local experimental model deployment")
    args = parser.parse_args()
    if args.with_inference and not args.local:parser.error("--with-inference requires --local")
    settings = local_settings(enable_inference=args.with_inference) if args.local else Settings()
    origin = urlparse(settings.public_origin)
    # Synthetic identity is never served on a public interface.
    host = "127.0.0.1" if settings.mode == "synthetic" else "0.0.0.0"
    uvicorn.run(create_app(settings), host=host, port=origin.port or 8000, proxy_headers=False, access_log=False)


if __name__ == "__main__":
    main()
