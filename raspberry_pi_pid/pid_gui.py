#!/usr/bin/env python3
"""Simple Tk desktop PID tuner for the supplied WHEELTEC firmware."""
import queue
import threading
import tkinter as tk
from tkinter import ttk, messagebox

from wheeltec_pid import WheeltecPID, NAMES, encode_value


class PIDWindow:
    def __init__(self, root):
        self.root = root
        self.board = None
        self.busy = False
        self.current = {}
        self.results = queue.Queue()
        self.controls = []
        root.title('WHEELTEC PID Tuner')
        root.minsize(640, 640)
        panel = ttk.Frame(root, padding=16)
        panel.pack(fill='both', expand=True)
        ttk.Label(panel, text='Balance car PID tuning', font=('', 17, 'bold')).pack(anchor='w')
        connection = ttk.Frame(panel)
        connection.pack(fill='x', pady=12)
        ttk.Label(connection, text='Serial port:').pack(side='left')
        self.port = ttk.Combobox(connection, width=28, values=self.ports())
        self.port.set('/dev/ttyUSB0')
        self.port.pack(side='left', padx=8)
        self.connection_button = ttk.Button(connection, text='Connect', command=self.connect)
        self.connection_button.pack(side='left')
        ttk.Label(panel, text='USART1 • 115200 baud • Values match STM32 variables').pack(anchor='w')
        grid = ttk.Frame(panel)
        grid.pack(fill='x', pady=12)
        grid.columnconfigure(0, weight=1)
        for col, label in enumerate(('Parameter', 'On board', 'New value', '')):
            ttk.Label(grid, text=label, font=('', 10, 'bold')).grid(row=0, column=col, sticky='w', padx=6)
        self.entries, self.readouts = {}, {}
        for row, name in enumerate(NAMES, 1):
            label = name.replace('_', ' ').title()
            if name == 'middle_angle':
                label += ' (degrees)'
            ttk.Label(grid, text=label).grid(row=row, column=0, sticky='w', padx=6, pady=5)
            readout = tk.StringVar(value='—')
            self.readouts[name] = readout
            ttk.Label(grid, textvariable=readout, width=12).grid(row=row, column=1, padx=6)
            entry = ttk.Entry(grid, width=12)
            entry.grid(row=row, column=2, padx=6)
            self.entries[name] = entry
            button = ttk.Button(grid, text='Apply', command=lambda n=name: self.apply(n))
            button.grid(row=row, column=3, padx=6)
            self.controls.extend((entry, button))
        actions = ttk.Frame(panel)
        actions.pack(fill='x', pady=8)
        for text, command in [('Read board', self.read), ('Save to flash', self.save),
                              ('Reload saved', self.reload)]:
            button = ttk.Button(actions, text=text, command=command)
            button.pack(side='left', padx=(0, 8))
            self.controls.append(button)
        ttk.Label(panel, text='Apply changes one parameter immediately. Save makes current board values persistent.\n'
                  'Turn Ki is stored but unused by this firmware. Whole numbers only.\n'
                  'Support the car with wheels clear. Disable motors before saving to flash.',
                  wraplength=600).pack(anchor='w', pady=8)
        self.status = tk.StringVar(value='Disconnected. Connect to read the current values.')
        ttk.Label(panel, textvariable=self.status, wraplength=600).pack(anchor='w', pady=8)
        root.protocol('WM_DELETE_WINDOW', self.close)
        self.update_controls()
        root.after(50, self.poll)

    @staticmethod
    def ports():
        try:
            from serial.tools.list_ports import comports
            return [p.device for p in comports()]
        except ImportError:
            return []

    def update_controls(self):
        for control in self.controls:
            control.configure(state='normal' if self.board and not self.busy else 'disabled')
        self.connection_button.configure(state='disabled' if self.busy else 'normal',
                                         text='Disconnect' if self.board else 'Connect')
        self.port.configure(state='disabled' if self.board or self.busy else 'normal')

    def run(self, operation, success, refresh=False):
        if self.busy:
            return
        self.busy = True
        self.status.set('Communicating with board…')
        self.update_controls()

        def worker():
            try:
                self.results.put((True, operation(), success, refresh))
            except Exception as error:
                self.results.put((False, str(error), '', False))
        threading.Thread(target=worker, daemon=True).start()

    def poll(self):
        try:
            ok, result, success, refresh = self.results.get_nowait()
        except queue.Empty:
            pass
        else:
            self.busy = False
            if ok:
                self.current = result
                for name, value in result.items():
                    self.readouts[name].set(str(value))
                    if refresh:
                        self.entries[name].delete(0, 'end')
                        self.entries[name].insert(0, str(value))
                self.status.set(success)
            else:
                self.status.set('Communication failed. A change may have applied; read the board before retrying.')
                messagebox.showerror('PID communication', result, parent=self.root)
            self.update_controls()
        self.root.after(50, self.poll)

    def connect(self):
        if self.board:
            self.board.close()
            self.board = None
            self.current = {}
            for value in self.readouts.values():
                value.set('—')
            self.status.set('Disconnected.')
            self.update_controls()
            return
        port = self.port.get().strip()
        if not port:
            messagebox.showerror('Serial port', 'Enter a serial device path.', parent=self.root)
            return

        def open_board():
            board = WheeltecPID(port)
            try:
                values = board.get()
            except Exception:
                board.close()
                raise
            self.board = board
            return values
        self.run(open_board, 'Connected. Board values loaded.', refresh=True)

    def read(self):
        self.run(self.board.get, 'Board values loaded; edit a value and click its Apply button.', refresh=True)

    def apply(self, name):
        try:
            value = int(self.entries[name].get())
            encode_value(name, value)
        except ValueError as error:
            messagebox.showerror('Invalid value', str(error), parent=self.root)
            return
        self.run(lambda: self.board.set(name, value),
                 f'{name} = {value} verified on board. Change is not yet saved to flash.')

    def save(self):
        if messagebox.askokcancel('Save to flash',
                'Support the car and disable its motors first. Flash saving interrupts balancing.\n\n'
                'Save the current ON-BOARD values? Unapplied edits are not saved.\n'
                'Firmware cannot confirm flash success; verify using Reload saved afterward.', parent=self.root):
            self.run(self.board.save, 'Save requested. Use Reload saved to verify persistence while the car is supported.')

    def reload(self):
        if messagebox.askokcancel('Reload saved values',
                'Replace current board values with flash values and discard edits in this window?\n'
                'Invalid flash causes firmware to load defaults. Support the car first.', parent=self.root):
            self.run(self.board.reload, 'Saved values reloaded. Compare with the values you intended to save.', refresh=True)

    def close(self):
        if self.busy:
            self.status.set('Wait for communication to finish before closing.')
            return
        if self.board:
            self.board.close()
        self.root.destroy()


if __name__ == '__main__':
    window = tk.Tk()
    PIDWindow(window)
    window.mainloop()
