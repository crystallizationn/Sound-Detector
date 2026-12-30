import sys
import threading
import time
import gui
import discord_api
import numpy as np
import sounddevice as sd
import tkinter as tk
from tkinter import ttk
from typing import Any
from dataclasses import dataclass

@dataclass
class AudioMonitor:
    """
    Monitors live system audio, updates the UI volume meter, and triggers
    Discord notifications and volume reports based on configured thresholds.
    """

    window: tk.Tk
    volume_bar: ttk.Progressbar
    noise_threshold: float
    noise_floor: float
    hertz_rate: int
    ping_cooldown: float
    volume_report_cooldown: float
    ping_user_on_alert: bool
    auto_ping: bool
    user_id: int
    first_webhook_url: str
    second_webhook_url: str
    active_messages: list[tuple[str, str]]
    messages_lock: threading.Lock
    notif_auto_delete_duration: int = 60
    volume_auto_delete_duration: int = 20
    last_ping_time: float = 0.0
    last_volume_report_time: float = 0.0
    last_auto_ping_time: float = 0.0


    def find_audio_device(self) -> tuple[int, int]:
        """
        Find a suitable audio input device for detecting system audio.
        """
        try:
            devices = sd.query_devices()
        except Exception:
            gui.SubmitSettings.show_fatal_error("Audio Device Failure", "Cannot query audio devices")
            sys.exit(1)

        for i, dev in enumerate(devices):
            name = dev["name"].lower()
            if dev["max_input_channels"] > 0 and (
                "cable" in name
                or "stereo mix" in name
                or "what u hear" in name
                or "loopback" in name
                or "blackhole" in name
            ):
                return i, dev["max_input_channels"]

        for i, dev in enumerate(devices):
            if dev["max_input_channels"] > 0:
                return i, dev["max_input_channels"]

        gui.SubmitSettings.show_fatal_error("Audio Device Failure", "No valid audio input device(s) found")
        sys.exit(1)


    def update_volume_bar(self, vol: float) -> None:
        """
        Update the live volume bar in the status window.
        """
        if self.volume_bar is not None and self.volume_bar.winfo_exists():
            self.volume_bar["value"] = min(vol * 400, 100)


    def send_volume_report(self, volume_norm: float) -> None:
        """
        Create and send a live volume report to the configured Discord webhook.
        """
        report = discord_api.VolumeReport(
            user_id=self.user_id,
            webhook_url=self.second_webhook_url,
            hertz_rate=self.hertz_rate,
            volume=volume_norm,
            noise_threshold=self.noise_threshold,
            noise_floor=self.noise_floor,
            auto_delete_duration=self.volume_auto_delete_duration,
            active_messages=self.active_messages,
            messages_lock=self.messages_lock,
        )
        report.send()


    def send_discord_ping(self, volume_norm: float, delete_time: int) -> None:
        """
        Create and send a Discord threshold alert notification.
        """
        if not self.first_webhook_url:
            return

        ping = discord_api.DiscordPing(
            user_id=self.user_id,
            webhook_url=self.first_webhook_url,
            alert_user=self.ping_user_on_alert,
            hertz_rate=self.hertz_rate,
            volume=volume_norm,
            noise_threshold=self.noise_threshold,
            ping_cooldown=self.ping_cooldown,
            notif_auto_delete_time=self.notif_auto_delete_duration,
            delete_time=delete_time,
            active_messages=self.active_messages,
            messages_lock=self.messages_lock,
        )
        ping.media_embed()


    def audio_callback(
        self,
        indata: np.ndarray,
        frames: int,
        time_info: Any,
        status: Any,
    ) -> None:
        """
        Process incoming audio and report significant volume levels.
        """
        current_time = time.time()

        volume_norm = float(np.sqrt(np.mean(indata**2)))
        self.window.after(0, self.update_volume_bar, volume_norm)

        if volume_norm > self.noise_floor:
            if current_time - self.last_volume_report_time > self.volume_report_cooldown:
                self.last_volume_report_time = current_time
                threading.Thread(
                    target=self.send_volume_report,
                    args=(volume_norm,),
                    daemon=True,
                ).start()

        if volume_norm > self.noise_threshold:
            if current_time - self.last_ping_time > self.ping_cooldown:
                delete_time = int(current_time) + self.notif_auto_delete_duration
                self.last_ping_time = current_time
                threading.Thread(
                    target=self.send_discord_ping,
                    args=(volume_norm, delete_time),
                    daemon=True,
                ).start()

        if self.auto_ping and (current_time - self.last_auto_ping_time >= 900):
            delete_time = int(current_time) + self.notif_auto_delete_duration
            self.last_auto_ping_time = current_time
            threading.Thread(
                target=self.send_discord_ping,
                args=(volume_norm, delete_time),
                daemon=True,
            ).start()


    def audio_listener(self) -> None:
        """
        Actively listen for incoming device audio to check for
        exceeded thresholds and/or track live volume.
        """
        device_index, input_channels = self.find_audio_device()
        self.last_auto_ping_time = time.time()

        with sd.InputStream(
            device=device_index,
            callback=self.audio_callback,
            channels=input_channels,
            samplerate=self.hertz_rate,
        ):
            while True:
                time.sleep(1)
