import sys
import settings
import tkinter as tk
from tkinter import Label, Entry, Button, Checkbutton, messagebox, ttk
from dataclasses import dataclass

@dataclass
class SubmitSettings:
    """
    Renders and manages the initial settings configuration form in Tkinter.
    """

    window: tk.Tk
    user_id: str
    first_webhook_url: str
    second_webhook_url: str
    noise_threshold: float
    noise_floor: float
    hertz_rate: int
    ping_cooldown: float
    volume_report_cooldown: float
    ping_user_on_alert: bool
    auto_ping: bool
    volume_bar: ttk.Progressbar | None = None


    def update_volume_bar(self, vol: float) -> None:
        """
        Live volume bar in the window that monitors sound.

        Args:
            vol (float): Volume
        """
        if self.volume_bar is not None and self.volume_bar.winfo_exists():
            self.volume_bar["value"] = min(vol * 400, 100)


    def setting_configuration(self) -> None:
        """
        Configures and displays the audio detection settings.
        """
        self.window.grid_columnconfigure((0, 1), weight=1)

        title_label = Label(
            self.window,
            font=("Arial", 25),
            text="Enter your settings in the boxes below",
        )
        title_label.grid(row=0, column=0, columnspan=2, pady=20)

        self.fields()


    def fields(self) -> None:
        """
        Create all setting input fields and action buttons in the form grid.
        """
        noise_threshold_entry = self.add_field("Noise Threshold: ", 1, self.noise_threshold)
        noise_floor_entry = self.add_field("Noise Floor: ", 2, self.noise_floor)
        sample_rate_entry = self.add_field("Sample Rate: ", 3, self.hertz_rate)
        ping_cooldown_entry = self.add_field("Ping Cooldown (s): ", 4, self.ping_cooldown)
        volume_report_cooldown_entry = self.add_field("Volume Report Cooldown (s): ", 5, self.volume_report_cooldown)

        Label(  # ping user on alert
            self.window,
            font=("Arial", 20),
            text="Ping User on Exceeded Threshold: ",
        ).grid(row=6, column=0, sticky="e", padx=10, pady=8)

        ping_user_var = tk.BooleanVar(value=self.ping_user_on_alert)
        Checkbutton(self.window, variable=ping_user_var).grid(row=6, column=1, sticky="w", padx=10, pady=8)

        Label(  # auto ping
            self.window,
            font=("Arial", 20),
            text="Auto Ping every 15 minutes: ",
        ).grid(row=7, column=0, sticky="e", padx=10, pady=8)

        auto_ping_var = tk.BooleanVar(value=self.auto_ping)
        Checkbutton(self.window, variable=auto_ping_var).grid(row=7, column=1, sticky="w", padx=10, pady=8)
        
        self.user_id_entry = self.add_field("User ID: ", 8, self.user_id, mask="*")
        self.first_webhook_url_entry = self.add_field("First Webhook URL: ", 9, self.first_webhook_url, mask="*")
        self.second_webhook_url_entry = self.add_field("Second Webhook URL: ", 10, self.second_webhook_url, mask="*")

        submit_button = Button(
            self.window,
            font=("Arial", 16),
            text="Submit",
            command=lambda: settings.SettingConfiguration(
                self.window,
                noise_threshold_entry,
                noise_floor_entry,
                sample_rate_entry,
                ping_cooldown_entry,
                volume_report_cooldown_entry,
                ping_user_var,
                auto_ping_var,
                self.user_id_entry,
                self.first_webhook_url_entry,
                self.second_webhook_url_entry,
            ).submit(),
        )

        self.showInfo = Button(
            self.window,
            font=("Arial", 16),
            text="Show Sensitive Info",
            command=self.show_sensitive_info,
        )

        submit_button.grid(row=11, column=0, columnspan=2, pady=20)
        self.showInfo.grid(row=12, column=0, columnspan=2)


    def add_field(self, text: str, row: int, default_val: int | float | str, mask: str = "") -> Entry:
        """
        Create a labeled Entry field in the settings grid.

        Args:
            text (str): The label text beside the input box.
            row (int): The grid row index where the label and input box are placed.
            default_val (int | float | str): The initial value pre-filled inside the input box.
            mask (str, optional): Character used to obscure sensitive text (e.g., "*"). Defaults to "".

        Returns:
            Entry: The main Tkinter Entry object.
        """
        label = Label(self.window, font=("Arial", 20), text=text)
        label.grid(row=row, column=0, sticky="e", padx=10, pady=8)

        entry = Entry(self.window, font=("Arial", 18), bg="White", fg="Black", insertbackground="Black", show=mask)
        entry.insert(0, str(default_val))
        entry.grid(row=row, column=1, sticky="w", padx=10, pady=8)
        return entry


    def show_sensitive_info(self) -> None:
        """
        Toggle the visibility of sensitive fields (i.e User ID and Discord webhook URLs).
        """
        entries = (self.user_id_entry, self.first_webhook_url_entry, self.second_webhook_url_entry)
        is_hidden = self.user_id_entry.cget("show") == "*"

        for entry in entries:
            entry.config(show="" if is_hidden else "*")

        self.showInfo.config(text="Hide Sensitive Info" if is_hidden else "Show Sensitive Info")


    @staticmethod
    def show_fatal_error(title: str, message: str) -> None:
        """
        Display an error popup even if the main Tkinter window isn't open yet.
        """
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror(title=title, message=message)
        root.destroy()
        sys.exit(1)
