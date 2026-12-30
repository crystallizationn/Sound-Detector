from dataclasses import dataclass
from datetime import datetime, timezone
import threading
import time
import requests

@dataclass
class DiscordPing:
    """
    Send a Discord notification when a sound exceeds the threshold.

    The notification mentions the configured user and includes the
    supplied sound-detection details. Successfully sent messages are
    automatically scheduled for deletion.
    """

    user_id: int
    webhook_url: str
    alert_user: bool
    hertz_rate: int
    volume: float
    noise_threshold: float
    ping_cooldown: float
    notif_auto_delete_time: float
    delete_time: int
    active_messages: list[tuple[str, str]]
    messages_lock: threading.Lock


    def calculate_pct(self) -> int:
        """
        Calculate the percentage by which the current volume
        exceeds the noise threshold.
        """
        if self.noise_threshold == 0:
            return 0
        return round(
            ((self.volume - self.noise_threshold) / self.noise_threshold) * 100
        )


    def media_embed(self) -> None:
        """
        Discord embeds sent in the notification messages that
        show the statistics of the exceed audio report (i.e % of exceeded threshold).
        """
        embed = {
            "title": "Audio Threshold Exceeded",
            "color": 0x5865F2,  # Blurple
            "fields": [
                {
                    "name": "Metric",
                    "value": "Live Volume\nThreshold",
                    "inline": True,
                },
                {
                    "name": "Value",
                    "value": f"**{self.volume:.3f}\n{self.noise_threshold}**",
                    "inline": True,
                },
                {
                    "name": "Status",
                    "value": f"**{self.calculate_pct()}%** over Threshold\nDeletes <t:{self.delete_time}:R>",
                    "inline": True,
                },
            ],
            "footer": {
                "text": f"Sample Rate: {self.hertz_rate}Hz - Cooldown: {self.ping_cooldown}s"
            },
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        data = {
            "content": (
                f"**Sound Detected - <@{self.user_id}>**"
                if self.alert_user
                else "**Sound Detected**"
            ),
            "embeds": [embed],
            "allowed_mentions": {"parse": ["users"]},
        }

        try:
            response = requests.post(
                f"{self.webhook_url}?wait=true", json=data, timeout=(2, 5)
            )
            if response.status_code in (200, 201):
                msg_id = response.json().get("id")
                deleter = AutoDelete(
                    self.webhook_url,
                    msg_id,
                    self.notif_auto_delete_time,
                    self.active_messages,
                    self.messages_lock,
                )
                deleter.schedule()
        except requests.RequestException:
            pass


@dataclass
class VolumeReport:
    """
    Send the current live volume level to a Discord webhook.

    The volume report includes the supplied sound-detection details.
    Successfully sent messages are automatically scheduled for deletion.
    """

    user_id: int
    webhook_url: str
    hertz_rate: int
    volume: float
    noise_threshold: float
    noise_floor: float
    auto_delete_duration: float
    active_messages: list[tuple[str, str]]
    messages_lock: threading.Lock


    def send(self) -> None:
        """
        Build and send the live volume report embed.
        """
        if not self.webhook_url:
            return

        delete_time = int(time.time() + self.auto_delete_duration)
        status = "Loud" if self.volume > self.noise_threshold else "Normal"

        embed = {
            "title": "**Live Volume Report**",
            "description": f"<@{self.user_id}>",
            "color": 0x57F287,  # Bright green
            "fields": [
                {"name": "Metric", "value": "Volume\nFloor", "inline": True},
                {
                    "name": "Level",
                    "value": f"**{self.volume:.3f}**\n{self.noise_floor}",
                    "inline": True,
                },
                {
                    "name": "Status",
                    "value": f"{status}\nDeletes <t:{delete_time}:R>",
                    "inline": True,
                },
            ],
            "footer": {"text": f"Sample Rate: {self.hertz_rate}Hz"},
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        data = {
            "embeds": [embed],
            "allowed_mentions": {"parse": ["users"]},
        }

        try:
            response = requests.post(
                f"{self.webhook_url}?wait=true", json=data, timeout=(1, 3)
            )
            if response.status_code in (200, 201):
                msg_id = response.json().get("id")
                deleter = AutoDelete(
                    self.webhook_url,
                    msg_id,
                    self.auto_delete_duration,
                    self.active_messages,
                    self.messages_lock,
                )
                deleter.schedule()
        except requests.RequestException:
            pass


@dataclass
class AutoDelete:
    """
    Delete an active Discord webhook message after a specified delay.
    """

    webhook_url: str
    msg_id: str | None
    delay: float
    active_messages: list[tuple[str, str]]
    messages_lock: threading.Lock


    def schedule(self) -> None:
        """
        Run the deletion timer in a background thread so it doesn't block.
        """
        if not self.webhook_url or not self.msg_id:
            return
        thread = threading.Thread(target=self.delete_worker, daemon=True)
        thread.start()


    def delete_worker(self) -> None:
        item = (self.webhook_url, self.msg_id)
        with self.messages_lock:
            self.active_messages.append(item)

        time.sleep(self.delay)

        try:
            requests.delete(
                f"{self.webhook_url}/messages/{self.msg_id}", timeout=5
            )
        except requests.RequestException:
            pass
        finally:
            with self.messages_lock:
                if item in self.active_messages:
                    self.active_messages.remove(item)
