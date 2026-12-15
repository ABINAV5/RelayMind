"""Check that the API keys in the root .env work. Read-only: creates nothing.

Run from the backend folder:
    venv\\Scripts\\python -m scripts.check_connections
"""

from __future__ import annotations

import logging
import warnings

from hindsight_client import Hindsight

from app.config import ConfigError, get_settings
from app.llm.gemini_client import GeminiClient, LLMError

logging.disable(logging.WARNING)
warnings.filterwarnings("ignore")


def check_gemini() -> bool:
    try:
        GeminiClient(get_settings()).generate("Reply with exactly: OK")
        print("✅ Gemini     : connected")
        return True
    except LLMError as exc:
        print(f"❌ Gemini     : {exc}")
        return False


def check_hindsight() -> bool:
    s = get_settings()
    client = Hindsight(base_url=s.hindsight_url, api_key=s.hindsight_api_key, timeout=30)
    try:
        # Step 1: is the server reachable? (needs no key permissions)
        version = client.get_version().api_version
        print(f"✅ Hindsight  : server reachable at {s.hindsight_url} (API {version})")
        # Step 2: can this key use the memory API?
        try:
            client.list_memories(s.hindsight_bank_id, limit=1)
            print(f"✅ Hindsight  : key accepted, bank '{s.hindsight_bank_id}' readable")
        except Exception as exc:
            status = getattr(exc, "status", None)
            if status == 404:
                print(f"✅ Hindsight  : key accepted (bank '{s.hindsight_bank_id}' not created yet, that's fine)")
            elif status in (401, 403):
                print(
                    f"❌ Hindsight  : key REJECTED ({status}). This key can't use the memory API.\n"
                    "               Create a Cloud API key at https://ui.hindsight.ai\n"
                    "               (Connect → Create API Key, or Organization → API Keys)\n"
                    "               and paste it into HINDSIGHT_API_KEY in .env."
                )
                return False
            else:
                print(f"❌ Hindsight  : unexpected error {status}: {type(exc).__name__}")
                return False
        return True
    except Exception as exc:
        print(f"❌ Hindsight  : server not reachable at {s.hindsight_url} ({type(exc).__name__})")
        return False
    finally:
        client.close()


def main() -> int:
    try:
        get_settings()
    except ConfigError as exc:
        print(f"❌ {exc}")
        return 1
    ok = all([check_gemini(), check_hindsight()])
    print("\nAll connections OK 🎉" if ok else "\nFix the ❌ items above, then run this again.")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
