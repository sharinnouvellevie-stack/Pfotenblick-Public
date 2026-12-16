"""Prepare one local chat attachment."""
from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
import queue
import re
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import ttk
from catalogue import CatalogueError, read_export
from local_share import prepare_local_share, explorer_command


class Window:
    def __init__(self, export, *, reveal=True, open_folder=True):
        self.path = Path(export).resolve(strict=True)
        self.data = read_export(self.path)
        self.local_share = None
        self.open_folder_on_ready = open_folder
        self.advanced_visible = False
        self.events = queue.Queue()
        self.cancel = threading.Event()
        self.worker = None
        self.closing = False
        self.root = tk.Tk()
        self.root.title('Pfotenblick – Datei für ChatGPT')
        self.root.geometry('760x560')
        self.root.minsize(720, 520)
        frame = ttk.Frame(self.root, padding=20)
        frame.pack(fill='both', expand=True)
        ttk.Label(frame, text='Dein Kleiderschrank für ChatGPT', font=('Segoe UI', 16, 'bold')).pack(anchor='w')
        count = f"{len(self.data['items'])} Kleidungseinträge · {len(self.data['outfits'])} Outfits · {len(self.data['images'])} ausgewählte Bilder"
        ttk.Label(frame, text=count, wraplength=650).pack(anchor='w', pady=(12, 6))
        ttk.Label(frame, text='Deine Datei wird jetzt vorbereitet. Der Ordner öffnet sich anschließend.\nZiehe die markierte Datei in deinen ChatGPT-Chat und schreibe deine Frage dazu.',
                  wraplength=680).pack(anchor='w', pady=8)
        ttk.Label(frame, text='Erst durch dein Anhängen erhält ChatGPT diese Daten.', wraplength=680).pack(anchor='w', pady=4)
        self.output = tk.Text(frame, height=4, wrap='word', state='disabled', font=('Segoe UI', 10))
        self.output.pack(fill='both', expand=True, pady=10)
        if self.data.get('photo_issues'):
            self.append(f"{len(self.data['photo_issues'])} vorgemerkte Bilder konnten nicht bereitgestellt werden. Enthalten sind nur die oben gezählten verfügbaren Bilder.")
        names={v['id']:v['name'] for v in self.data['outfits']}
        for photo in self.data['images']:
            self.append('Ausgewähltes Bild: ' + json.dumps(names[photo['outfit_id']],ensure_ascii=False))
        buttons = ttk.Frame(frame)
        buttons.pack(fill='x', pady=(4, 0))
        self.folder_button = ttk.Button(buttons, text='Datei im Ordner zeigen', command=self.show_file, state='disabled')
        self.folder_button.pack(side='left')
        self.retry_button = ttk.Button(buttons, text='Erneut vorbereiten', command=self.prepare_local, state='disabled')
        self.retry_button.pack(side='left', padx=8)
        ttk.Button(buttons, text='Schließen', command=self.close).pack(side='right')
        self.status = tk.StringVar(value='Datei wird vorbereitet …')
        ttk.Label(frame, textvariable=self.status, wraplength=650).pack(anchor='w', pady=(12, 0))
        self.advanced = ttk.Frame(frame)
        self.root.protocol('WM_DELETE_WINDOW', self.close)
        self.root.after(100, self.pump)
        self.root.after(150, self.prepare_local)
        if not reveal: self.root.withdraw()

    def prepare_local(self):
        if self.worker and self.worker.is_alive(): return
        def run():
            try:
                result = prepare_local_share(self.path, cancelled=self.cancel.is_set)
                self.events.put(('local_ready', result))
            except Exception as error:
                self.events.put(('error', str(error) if isinstance(error, CatalogueError) else 'Die Datei konnte nicht vorbereitet werden. Bitte erneut versuchen.'))
        self.status.set('Deine Kleidungsliste und ausgewählten Bilder werden vorbereitet …')
        self.start(run)

    def show_file(self):
        if not self.local_share: return
        try:
            if os.name == 'nt':
                subprocess.Popen(explorer_command(self.local_share.primary), shell=False)
            else:
                raise OSError('Folder opening is supported on Windows')
        except OSError:
            self.append('Die Datei ist bereit. Öffne diesen Ordner: ' + str(self.local_share.directory))

    def append(self, message):
        self.output.configure(state='normal')
        self.output.insert('end', message + '\n')
        self.output.see('end')
        self.output.configure(state='disabled')

    def start(self, operation):
        if self.worker and self.worker.is_alive():
            return
        self.cancel.clear()
        self.retry_button.configure(state='disabled')
        self.worker = threading.Thread(target=operation, daemon=False)
        self.worker.start()

    def pump(self):
        try:
            while True:
                kind, message = self.events.get_nowait()
                if kind == 'local_ready':
                    self.local_share = message
                    self.status.set('Fertig. Hänge die markierte Datei an deinen ChatGPT-Chat an.')
                    self.append('Deine Datei: ' + str(message.primary))
                    if message.selected_images == 0: self.append('Keine Outfitbilder ausgewählt; die Datei enthält deine Kleidungsliste und Outfits.')
                    self.folder_button.configure(state='normal')
                    self.retry_button.configure(state='normal')
                    if self.open_folder_on_ready: self.show_file()
                    continue
                self.append(message)
                if kind in ('done', 'error'):
                    self.status.set(message)
                    self.retry_button.configure(state='normal')
        except queue.Empty:
            pass
        if self.closing and (not self.worker or not self.worker.is_alive()):
            self.root.destroy()
            return
        self.root.after(100, self.pump)

    def close(self):
        if self.worker and self.worker.is_alive():
            self.closing = True
            self.cancel.set()
            self.status.set('Der laufende Schritt wird beendet. Das Fenster schließt danach.')
        else:
            self.root.destroy()

    def run(self):
        self.root.mainloop()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--catalogue', type=Path)
    parser.add_argument('--self-test', action='store_true')
    args = parser.parse_args()
    if args.self_test:
        # Exercise the real automatic local-file flow without an installed CLI,
        # browser launch, real inventory, token or network request.
        try:
            import tempfile
            import time
            from gui_fixture import write_fixture
            with tempfile.TemporaryDirectory() as directory:
                export = write_fixture(Path(directory))
                window = Window(export, reveal=False, open_folder=False)
                deadline = time.monotonic() + 20
                while window.local_share is None and time.monotonic() < deadline:
                    window.root.update(); time.sleep(0.02)
                assert window.local_share is not None and window.local_share.primary.is_file()
                assert not window.advanced_visible and not (export.parent / 'receipt.ok').exists()
                window.root.destroy()
        except Exception:
            raise SystemExit(1)
        return
    if args.catalogue is None:
        parser.error('--catalogue is required')
    try:
        Window(args.catalogue).run()
    except Exception as error:
        from tkinter import messagebox
        root = tk.Tk(); root.withdraw()
        messagebox.showerror('Pfotenblick – KI-Freigabe', str(error) if isinstance(error, CatalogueError) else 'Die KI-Freigabe konnte nicht geöffnet werden.')
        root.destroy()
        raise SystemExit(1)


if __name__ == '__main__':
    main()
