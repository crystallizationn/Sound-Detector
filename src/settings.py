import sys
import tkinter as tk
from tkinter import messagebox


def show_fatal_error(title: str, message: str) -> None:
    """
    Display an error popup even if the main Tkinter window isn't open yet.
    """
    root = tk.Tk()
    root.withdraw()
    messagebox.showerror(title=title, message=message)
    root.destroy()
    sys.exit(1)
