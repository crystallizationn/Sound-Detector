import os
import sys
import threading
import time
import requests
import json
import discord_api
import audio
import tkinter as tk
from tkinter import messagebox, ttk
from pathlib import Path
from datetime import datetime, timezone
from dotenv import load_dotenv
from dataclasses import dataclass

env_template = (  # .env content
    "# Atleast ONE webhook URL MUST be filled in for the script to actually"
    "\n# do something inside of just quietly detecting for noise in the background."
    "\n\n# Discord Webhook URL for loud sound alerts"
    "\nNOTIFY_USER_URL="
    "\n\n# Discord Webhook URL for live volume reports"
    "\nVOLUME_REPORT_URL="
    "\n\n# Your Discord User ID (numbers only, required)"
    "\nUSER_ID=\n"
)

notif_auto_delete_duration = 60  # seconds
volume_auto_delete_duration = 20  # seconds

# Saved settings will go here
DEFAULT_CONFIG = {  # config.json
    "noise_threshold": 0.1,
    "noise_floor": 0.01,
    "sample_rate_hz": 44100,
    "ping_cooldown": 5.0,
    "volume_report_cooldown": 2.0,
    "ping_user_on_alert": True,
    "auto_ping": False,
}

last_volume_report_time = 0
active_messages = []
messages_lock = threading.Lock()

@dataclass
class SettingConfiguration:
    """
    Validates user input, saves configuration files, and transitions
    the UI into the live audio-monitoring status window.
    """

    window: tk.Tk
    noiseThreshold: tk.Entry
    noiseFloor: tk.Entry
    sampleRate: tk.Entry
    pingCooldown: tk.Entry
    volumeReportCooldown: tk.Entry
    alertUser: tk.BooleanVar
    autoPing: tk.BooleanVar
    userID: tk.Entry
    firstWebhookUrl: tk.Entry
    secondWebhookUrl: tk.Entry
    version: str = "2.3.0"


    def submit(self) -> None:
        """
        Validate all form fields, store them on self, and open the status window.
        """
        try:
            noise_threshold = float(self.noiseThreshold.get())
            noise_floor = float(self.noiseFloor.get())
            hertz_rate = int(self.sampleRate.get())
            ping_cooldown = float(self.pingCooldown.get())
            volume_report_cooldown = float(self.volumeReportCooldown.get())
            ping_user_on_alert = bool(self.alertUser.get())
            auto_ping = bool(self.autoPing.get())
            user_id = int(self.userID.get().strip())
            first_webhook_url = str(self.firstWebhookUrl.get().strip())
            second_webhook_url = str(self.secondWebhookUrl.get().strip())

            if any(x < 0 for x in (noise_floor, ping_cooldown, volume_report_cooldown)):
                messagebox.showerror(
                    "Invalid Settings",
                    "Noise Floor, Ping Cooldown and Volume Report Cooldown "
                    "cannot be under 0 and must be at absolute value.",
                )
                return
            elif noise_threshold <= 0:
                messagebox.showerror("Invalid Settings", "Noise Threshold cannot be under 0.")
                return
            elif hertz_rate < 24100:
                messagebox.showerror("Invalid Settings", "Hertz Rate cannot be under 24100.")
                return
            elif user_id < 0:
                messagebox.showerror("Invalid Settings", "User ID must be positive numbers only.")
                return
            elif not first_webhook_url.startswith("https://discord") and not second_webhook_url.startswith("https://discord"):
                messagebox.showerror("Invalid Settings", "Webhook(s) must start with https://discord")
                return

        except Exception as e:
            messagebox.showerror("Invalid Settings", f"Invalid input entered: {e}")
            return

        # Save validated values onto self so other methods can access them
        self.noise_threshold = noise_threshold
        self.noise_floor = noise_floor
        self.hertz_rate = hertz_rate
        self.ping_cooldown = ping_cooldown
        self.volume_report_cooldown = volume_report_cooldown
        self.ping_user_on_alert = ping_user_on_alert
        self.auto_ping = auto_ping
        self.user_id = user_id
        self.first_webhook_url = first_webhook_url
        self.second_webhook_url = second_webhook_url

        self.status_window()


    def get_file_path(self, filename: str) -> Path:
        """
        Resolve the external file(s) beside the script or executable.
        """
        if getattr(sys, "frozen", False):
            return Path(sys.executable).resolve().parent / filename
        return Path(__file__).resolve().parent.parent / filename


    def load_config(self) -> dict:
        """
        Loads the configuration from CONFIG_FILE, creating it with default values if missing.
        """
        if not os.path.exists(self.CONFIG_FILE):
            with open(self.CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(DEFAULT_CONFIG, f, indent=4)
            return DEFAULT_CONFIG.copy()

        with open(self.CONFIG_FILE, "r", encoding="utf-8") as f:
            saved = json.load(f)
            return {**DEFAULT_CONFIG, **saved}


    def save_config(self, cfg: dict) -> None:
        """
        Saves the given configuration dictionary to CONFIG_FILE as formatted JSON.
        """
        with open(self.CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=4)


    def create_env(self) -> None:
        """
        Creates an .env file in the user directory for required fields.
        """
        if not self.env_path.exists():
            with open(self.env_path, "w", encoding="utf-8") as f:
                f.write(env_template)
        else:
            load_dotenv(dotenv_path=self.env_path, override=True)


    def save_env(self, notify_url: str, volume_url: str, user_id: int | str) -> None:
        """
        Saves the Discord Webhook URLs and User ID to the .env file.
        """
        content = (
            "# Atleast ONE webhook URL MUST be filled in for the script to actually"
            "\n# do something inside of just quietly detecting for noise in the background."
            "\n\n# Discord Webhook URL for loud sound alerts"
            f"\nNOTIFY_USER_URL={notify_url}"
            "\n\n# Discord Webhook URL for live volume reports"
            f"\nVOLUME_REPORT_URL={volume_url}"
            "\n\n# Your Discord User ID (numbers only, required)"
            f"\nUSER_ID={user_id}\n"
        )
        self.env_path.write_text(content, encoding="utf-8")


    def status_window(self) -> None:
        """
        Persist settings to disk and swap the existing window to the status view.
        """
        self.env_path = self.get_file_path(".env")
        self.CONFIG_FILE = self.get_file_path("config.json")

        config = self.load_config()
        config["noise_threshold"] = self.noise_threshold
        config["noise_floor"] = self.noise_floor
        config["sample_rate_hz"] = self.hertz_rate
        config["ping_cooldown"] = self.ping_cooldown
        config["volume_report_cooldown"] = self.volume_report_cooldown
        config["ping_user_on_alert"] = self.ping_user_on_alert
        config["auto_ping"] = self.auto_ping
        config["user_id"] = self.user_id
        config["first_webhook_url"] = self.first_webhook_url
        config["second_webhook_url"] = self.second_webhook_url
        self.save_config(config)
        self.save_env(self.first_webhook_url, self.second_webhook_url, self.user_id)

        # Clear the settings form instead of creating a new window
        for widget in self.window.winfo_children():
            widget.destroy()

        # Resize to a status window
        self.window.geometry("420x325")
        tk.Label(self.window, font=("Arial", 20, "bold"), text="Listening for Audio...").pack(pady=(25, 8))
        tk.Label(
            self.window,
            font=("Arial", 14),
            text=f"Threshold: {self.noise_threshold} | Floor: {self.noise_floor}",
        ).pack(pady=(0, 10))

        self.volume_bar = ttk.Progressbar(
            self.window, orient="horizontal", length=300, mode="determinate", maximum=100
        )
        self.volume_bar.pack(pady=(0, 15))

        tk.Button(self.window, font=("Arial", 15), text="Test Webhook", width=18, command=self.test_webhooks).pack(pady=5)
        tk.Button(self.window, font=("Arial", 15), text="Delete Messages", width=18, command=self.delete_all_messages).pack(pady=5)
        tk.Button(self.window, font=("Arial", 15), text="Stop & Quit", width=18, command=self.on_close).pack(pady=5)

        monitor = audio.AudioMonitor(
            window=self.window,
            volume_bar=self.volume_bar,
            noise_threshold=self.noise_threshold,
            noise_floor=self.noise_floor,
            hertz_rate=self.hertz_rate,
            ping_cooldown=self.ping_cooldown,
            volume_report_cooldown=self.volume_report_cooldown,
            ping_user_on_alert=self.ping_user_on_alert,
            auto_ping=self.auto_ping,
            user_id=self.user_id,
            first_webhook_url=self.first_webhook_url,
            second_webhook_url=self.second_webhook_url,
            active_messages=active_messages,
            messages_lock=messages_lock,
        )
        threading.Thread(target=monitor.audio_listener, daemon=True).start()


    def test_webhooks(self) -> None:
        """
        Send a test message to all configured Discord webhooks.
        """
        def _worker() -> None:
            results = []
            delete_time = int(time.time()) + volume_auto_delete_duration

            targets = [
                ("Alert Webhook", self.first_webhook_url),
                ("Volume Webhook", self.second_webhook_url),
            ]

            for label, url in targets:
                if not url:
                    continue

                embed = {
                    "title": f"{label} Test",
                    "description": f"Connection test from Sound Detector {self.version}",
                    "color": 0xFF0000,
                    "fields": [
                        {
                            "name": "Status",
                            "value": f"Deletes <t:{delete_time}:R>",
                            "inline": True,
                        }
                    ],
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
                data = {
                    "content": f"**Webhook Test - <@{self.user_id}>**" if self.ping_user_on_alert else "**Webhook Test**",
                    "embeds": [embed],
                    "allowed_mentions": {"parse": ["users"]},
                }

                try:
                    res = requests.post(f"{url}?wait=true", json=data, timeout=(2, 5))
                    if res.status_code in (200, 201):
                        msg_id = res.json().get("id")
                        discord_api.AutoDelete(
                            webhook_url=url,
                            msg_id=msg_id,
                            delay=volume_auto_delete_duration,
                            active_messages=active_messages,
                            messages_lock=messages_lock,
                        ).schedule()
                        results.append(f"* {label}: Success")
                    else:
                        results.append(f"* {label}: Failed (HTTP {res.status_code})")
                except requests.RequestException as e:
                    results.append(f"* {label}: Error ({e})")

            summary = "\n".join(results) if results else "No webhook URLs configured."
            self.window.after(0, lambda: messagebox.showinfo("Test Webhook Results", summary))

        threading.Thread(target=_worker, daemon=True).start()


    def delete_all_messages(self) -> None:
        """
        Immediately delete all tracked active Discord webhook messages.
        """
        def _worker() -> None:
            with messages_lock:
                to_delete = list(active_messages)
                active_messages.clear()

            if not to_delete:
                self.window.after(0, lambda: messagebox.showinfo("Delete Messages", "No active messages to delete."))
                return

            deleted_count = 0
            for webhook_url, msg_id in to_delete:
                try:
                    res = requests.delete(f"{webhook_url}/messages/{msg_id}", timeout=5)
                    if res.status_code in (200, 204):
                        deleted_count += 1
                except requests.RequestException:
                    pass

            self.window.after(
                0,
                lambda: messagebox.showinfo(
                    "Delete Messages",
                    f"Deleted {deleted_count} of {len(to_delete)} active message(s).",
                ),
            )

        threading.Thread(target=_worker, daemon=True).start()


    def on_close(self) -> None:
        """
        Completely quit and destroy the window, exiting the script.
        """
        self.window.quit()
        self.window.destroy()
        sys.exit(0)
