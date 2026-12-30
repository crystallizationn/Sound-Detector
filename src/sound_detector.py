import os
import sys
import json
import gui
import settings
import tkinter as tk
from pathlib import Path
from dotenv import load_dotenv

# Sound Detector Script
# v2.3.0

version = "v2.3.0"


def get_file_path(filename: str) -> Path:
    """
    Resolve external config/env files beside the script or executable.
    """
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent / filename
    return Path(__file__).resolve().parent.parent / filename


def load_startup_config(config_path: Path) -> dict:
    """
    Load config.json from disk, creating it with defaults if missing.
    """
    defaults = {
        **settings.DEFAULT_CONFIG,
        "auto_ping": False,
    }
    if not config_path.exists():
        with open(config_path, "w", encoding="utf-8") as f:
            json.dump(defaults, f, indent=4)
        return defaults.copy()

    with open(config_path, "r", encoding="utf-8") as f:
        saved = json.load(f)
        return {**defaults, **saved}


def main() -> None:
    """
    Initialize the environment, configure the GUI window, and start the main event loop.
    """
    env_path = get_file_path(".env")
    config_path = get_file_path("config.json")

    if not env_path.exists():
        env_path.write_text(settings.env_template, encoding="utf-8")
    else:
        load_dotenv(dotenv_path=env_path, override=True)

    config = load_startup_config(config_path)

    first_webhook_url = os.getenv("NOTIFY_USER_URL") or ""
    second_webhook_url = os.getenv("VOLUME_REPORT_URL") or ""
    user_id = os.getenv("USER_ID") or ""

    window = tk.Tk()
    window.withdraw()

    width = 800
    height = 800
    screen_width = window.winfo_screenwidth()
    screen_height = window.winfo_screenheight()
    x = int((screen_width / 2) - (width / 2))
    y = int((screen_height / 2) - (height / 2))
    window.title(f"Sound Detector {version}")
    window.geometry(f"{width}x{height}+{x}+{y}")

    def on_close() -> None:
        window.quit()
        window.destroy()
        sys.exit(0)

    window.protocol("WM_DELETE_WINDOW", on_close)

    form = gui.SubmitSettings(
        window=window,
        user_id=user_id,
        first_webhook_url=first_webhook_url,
        second_webhook_url=second_webhook_url,
        noise_threshold=config["noise_threshold"],
        noise_floor=config["noise_floor"],
        hertz_rate=config["sample_rate_hz"],
        ping_cooldown=config["ping_cooldown"],
        volume_report_cooldown=config["volume_report_cooldown"],
        ping_user_on_alert=config["ping_user_on_alert"],
        auto_ping=config["auto_ping"],
    )
    form.setting_configuration()

    window.deiconify()
    window.mainloop()


if __name__ == "__main__":
    main()
