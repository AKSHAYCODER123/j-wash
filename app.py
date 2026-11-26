"""Convenience entrypoint for running JWASH locally."""

from jwash import create_app, main

app = create_app()

if __name__ == "__main__":
    main()
