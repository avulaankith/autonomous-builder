"""AutoBuilder entry point."""

from dotenv import load_dotenv
load_dotenv()  # Load .env before anything else

from .cli.app import app

if __name__ == "__main__":
    app()
